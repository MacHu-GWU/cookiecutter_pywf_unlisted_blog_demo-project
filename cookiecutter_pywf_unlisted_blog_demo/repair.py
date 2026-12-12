# -*- coding: utf-8 -*-

"""
Batch repair pipeline for the ``blog_id`` field of blogs.

Built on the three-level model (Group / SubGroup / Blog) and the parser / emitter.

Scope: the SubGroup and Blog levels (both have a ``blog_id``). The Group level
is skipped (it has no metadata).

Design contract:

- Once a ``blog_id`` is VALID it is **never touched** (it is permanent for life).
  Only MISSING ids get a new ID.

  **Why:** the blog_id is part of a public URL. Once a search engine has indexed
  it or a reader has bookmarked it, changing the ID turns every old link into a
  404. A VALID ID is therefore a committed contract.

- An INVALID ``blog_id`` **fails fast** with :class:`InvalidBlogIdError`,
  showing the bad value.

  **Why:** an INVALID id is almost always a published id with a typo (a
  character added, dropped or swapped). Replacing it would move the post to a
  new URL, leave the old page live with stale content, and let a later
  ``delete-orphans`` break every link readers hold. The author restores the
  old value by hand instead.

- A duplicate ``blog_id`` **fails fast** with :class:`DuplicateBlogIdError`.

  **Why:** two posts sharing one ID means their public URLs collide, and the one
  uploaded later overwrites the earlier one. That is data corruption, so the run
  must stop before any write.

- Only ``blog_id`` is repaired. The local link line is the build's job
  (:func:`~.local_link.sync_local_link`): a document without a VALID
  ``blog_id`` has no link yet.

- Write-back goes through the emitter: the front matter is normalized, the body
  is preserved byte for byte.
"""

from __future__ import annotations

import dataclasses
import enum
from pathlib import Path

from .emitter import emit_blog
from .emitter import emit_subgroup
from .logger import logger
from .models import DocField
from .models import FieldStatusEnum
from .parser import frontmatter_error
from .parser import parse_blog
from .parser import parse_subgroup
from .paths import path_enum
from .scanner import is_valid_blog_dir
from .scanner import is_valid_group_dir
from .utils import new_blog_id

# Why 10,000: a 57-character charset at 16 positions gives ≈ 2.4×10^28 combinations.
# Even with thousands of existing IDs, the chance of a collision per draw is
# < 10^-24, so 10,000 retries never run out in practice. The number is only a
# safety net against an infinite loop if the RNG fails.
_MAX_ID_GENERATION_RETRIES = 10_000


class DocLevelEnum(str, enum.Enum):
    subgroup = "subgroup"
    blog = "blog"


# ============================================================================
# Report data structures
# ============================================================================


@dataclasses.dataclass(frozen=True)
class FieldChange:
    """An old -> new change of one field. ``old`` is ``None`` when the field was MISSING."""

    # fmt: off
    old: str | None
    new: str
    # fmt: on


@dataclasses.dataclass(frozen=True)
class DocUpdate:
    """The changes repair makes to one document."""

    # fmt: off
    path: Path
    level: DocLevelEnum
    blog_id: FieldChange
    # fmt: on


@dataclasses.dataclass(frozen=True)
class RepairReport:
    """Return value of :func:`repair_blog_ids`."""

    # fmt: off
    real_run: bool
    in_scope: int
    to_update: list[DocUpdate]
    unreadable: list[Path] = dataclasses.field(default_factory=list)  #: Skipped: front matter is not valid YAML.
    # fmt: on

    def blog_id_generated_count(self) -> int:
        return sum(1 for u in self.to_update if u.blog_id is not None)


class DuplicateBlogIdError(ValueError):
    """Two or more documents share the same VALID ``blog_id``."""


class InvalidBlogIdError(ValueError):
    """One or more documents have an INVALID ``blog_id``; restore it by hand."""


# ============================================================================
# Internal: scanning and shared helpers
# ============================================================================


@dataclasses.dataclass
class _ParsedDoc:
    """Uniform wrapper around a SubGroup / Blog parse result, for batch processing."""

    # fmt: off
    path: Path
    level: DocLevelEnum
    blog_id_field: DocField[str]
    content: str  # original file content, re-parsed and emitted on write-back
    # fmt: on


def _scan_docs(dir_blogs: Path) -> list[_ParsedDoc]:
    """Scan dir_blogs and return the parse results of every SubGroup and Blog."""
    results: list[_ParsedDoc] = []

    for group_dir in sorted(dir_blogs.iterdir()):
        if not is_valid_group_dir(group_dir):
            continue

        for sg_dir in sorted(group_dir.iterdir()):
            if not is_valid_group_dir(sg_dir):
                continue

            # SubGroup README
            sg_readme = sg_dir / "README.md"
            if sg_readme.is_file():
                content = sg_readme.read_text(encoding="utf-8")
                doc = parse_subgroup(content)
                results.append(
                    _ParsedDoc(
                        path=sg_readme,
                        level=DocLevelEnum.subgroup,
                        blog_id_field=doc.metadata.blog_id,
                        content=content,
                    )
                )

            # Blog READMEs
            for blog_dir in sorted(sg_dir.iterdir()):
                if not is_valid_blog_dir(blog_dir):
                    continue
                blog_readme = blog_dir / "README.md"
                if blog_readme.is_file():
                    content = blog_readme.read_text(encoding="utf-8")
                    doc = parse_blog(content)
                    results.append(
                        _ParsedDoc(
                            path=blog_readme,
                            level=DocLevelEnum.blog,
                            blog_id_field=doc.metadata.blog_id,
                            content=content,
                        )
                    )

    return results


def _format_duplicate_error(by_id: dict[str, list[Path]]) -> str:
    lines: list[str] = []
    for bid, paths in by_id.items():
        lines.append(f"Duplicate blog_id: {bid!r}")
        for p in paths:
            lines.append(f"  {p.absolute().as_uri()}")
    return "\n".join(lines)


def _format_invalid_error(invalid: list[_ParsedDoc]) -> str:
    lines = [
        "Invalid blog_id: repair never replaces one, because the page may be "
        "published under the original value. Restore it by hand (see git log), "
        "or clear the value to get a new blog_id."
    ]
    for pd in invalid:
        lines.append(f"  {pd.path.absolute().as_uri()}")
        lines.append(
            f"    blog_id: {pd.blog_id_field.raw!r} ({pd.blog_id_field.error})"
        )
    return "\n".join(lines)


def _generate_unique_blog_id(taken: set[str]) -> str:
    for _ in range(_MAX_ID_GENERATION_RETRIES):
        bid = new_blog_id()
        if bid not in taken:
            return bid
    raise RuntimeError(
        f"failed to generate a unique blog_id within "
        f"{_MAX_ID_GENERATION_RETRIES} retries"
    )


def _make_valid_field(value):
    return DocField(status=FieldStatusEnum.VALID, raw=str(value), value=value)


_LEVEL_PARSE_EMIT = {
    DocLevelEnum.subgroup: (parse_subgroup, emit_subgroup),
    DocLevelEnum.blog: (parse_blog, emit_blog),
}


def _write_back_doc(
    path: Path,
    content: str,
    level: DocLevelEnum,
    new_blog_id: str,
) -> None:
    """Re-parse, replace blog_id, and emit back to disk (for both SubGroup and Blog)."""
    parse_fn, emit_fn = _LEVEL_PARSE_EMIT[level]
    doc = parse_fn(content)
    new_metadata = doc.metadata.model_copy(
        update={"blog_id": _make_valid_field(new_blog_id)}
    )
    new_doc = doc.model_copy(update={"metadata": new_metadata})
    path.write_text(emit_fn(new_doc), encoding="utf-8")


# ============================================================================
# Public API
# ============================================================================


def repair_blog_ids(
    dir_blogs: Path | None = None,
    real_run: bool = False,
    verbose: bool = False,
) -> RepairReport:
    """
    Scan every SubGroup and Blog README.md under ``dir_blogs`` and give each
    MISSING ``blog_id`` a new unique one.

    Four stages: scan + parse -> invalid and duplicate check -> batch generate
    -> write back. Nothing is written when a check fails.

    :param dir_blogs: root directory to scan, defaults to :attr:`PathEnum.dir_blogs`.
    :param real_run: default False means dry-run; only True writes files.
    :param verbose: default False is silent; True prints progress per file.

    :raises InvalidBlogIdError: if a ``blog_id`` is INVALID (never replaced).
    :raises DuplicateBlogIdError: if a ``blog_id`` is duplicated.
    :raises FileNotFoundError: if ``dir_blogs`` does not exist.
    """
    with logger.disabled(disable=not verbose):
        return _repair_impl(dir_blogs=dir_blogs, real_run=real_run)


def _repair_impl(
    dir_blogs: Path | None,
    real_run: bool,
) -> RepairReport:
    if dir_blogs is None:
        dir_blogs = path_enum.dir_blogs

    logger.ruler(f"🛠️  Repair blog_id (real_run={real_run})")
    logger.info("Legend:  ✅ no change  ✏️ will update  🆕 new blog_id")
    logger.info(f"📂 scanning {dir_blogs}")

    if not dir_blogs.is_dir():
        raise FileNotFoundError(f"blogs directory not found: {dir_blogs}")

    # === 1. Scan + parse ===
    parsed = _scan_docs(dir_blogs)
    logger.info(f"🔍 found {len(parsed)} documents (subgroup + blog)")

    # === 2. INVALID ids and duplicates stop the run before any write ===
    invalid = [
        pd
        for pd in parsed
        if pd.blog_id_field.is_invalid and frontmatter_error(pd.content) is None
    ]
    if invalid:
        raise InvalidBlogIdError(_format_invalid_error(invalid))
    by_id: dict[str, list[Path]] = {}
    for pd in parsed:
        if pd.blog_id_field.is_valid:
            by_id.setdefault(pd.blog_id_field.value, []).append(pd.path)
    duplicates = {bid: paths for bid, paths in by_id.items() if len(paths) > 1}
    if duplicates:
        raise DuplicateBlogIdError(_format_duplicate_error(duplicates))

    # === 3. Batch generate new IDs ===
    taken: set[str] = set(by_id.keys())
    to_update: list[DocUpdate] = []
    unreadable: list[Path] = []
    for pd in parsed:
        if pd.blog_id_field.is_valid:
            logger.info(f"  ✅ {pd.path}")
            continue
        error = frontmatter_error(pd.content)
        if error is not None:
            # Rewriting would drop every field the author typed: fix it by hand.
            unreadable.append(pd.path)
            logger.info(f"  ⚠️  {pd.path}: {error}; fix it by hand, skipped")
            continue
        new_id = _generate_unique_blog_id(taken)
        taken.add(new_id)
        change = FieldChange(old=pd.blog_id_field.raw, new=new_id)
        to_update.append(DocUpdate(path=pd.path, level=pd.level, blog_id=change))
        logger.info(f"  ✏️  {pd.path}  (🆕 blog_id={change.old!r}->{change.new!r})")

    # === 4. Write back (real run only) ===
    if real_run:
        path_to_parsed = {pd.path: pd for pd in parsed}
        for upd in to_update:
            pd = path_to_parsed[upd.path]
            _write_back_doc(pd.path, pd.content, pd.level, upd.blog_id.new)
        logger.info(f"💾 wrote {len(to_update)} files")
    else:
        logger.info(f"📝 dry-run: would update {len(to_update)} files")

    return RepairReport(
        real_run=real_run,
        in_scope=len(parsed),
        to_update=to_update,
        unreadable=unreadable,
    )

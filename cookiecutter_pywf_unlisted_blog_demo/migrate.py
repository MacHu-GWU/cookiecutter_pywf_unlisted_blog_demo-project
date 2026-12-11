# -*- coding: utf-8 -*-

"""
One-time migration from the old README format to YAML front matter.

The old format kept the structured fields in a blockquote under the H1::

    ---
    blog_id: KiD5drreWe3gqKtd
    ---

    # Title

    > - **主题**: what the post covers
    > - **作者**: Author
    > - **更新时间**: 2026-11-29
    > - **本文链接**: [https://...](https://...)

The new format keeps them in the front matter and drops the link, which is
derived from ``blog_id`` at build time::

    ---
    blog_id: KiD5drreWe3gqKtd
    description: "what the post covers"
    author: "Author"
    created_at: "2026-11-29"
    updated_at: "2026-11-29"
    ---

    # Title

Field mapping: 主题 -> ``description``, 作者 -> ``author``, 更新时间 -> both
``created_at`` and ``updated_at`` (the old format had no creation date),
本文链接 -> dropped. On a subgroup, the old hand-maintained AI reading line
above ``## 文章目录`` is dropped too: the build now adds that link.

A value already in the front matter wins over the blockquote. A file without
the old blockquote is left alone, so the migration can run any number of times.
"""

from __future__ import annotations

import dataclasses
import enum
import re
from pathlib import Path

from .constants import AI_READER_BASE_URL
from .constants import FRONTMATTER_DELIMITER
from .constants import INDEX_PAGE_TOC_HEADING
from .constants import MetadataKeyEnum
from .emitter import emit_blog
from .emitter import emit_subgroup
from .logger import logger
from .parser import _parse_raw
from .parser import parse_blog
from .parser import parse_subgroup
from .paths import path_enum
from .scanner import is_valid_blog_dir
from .scanner import is_valid_group_dir

# Old blockquote field: `> - **<key>**: <value>`, ASCII or full-width colon.
_LEGACY_FIELD_RE = re.compile(r"^>\s*-\s*\*\*([^*]+)\*\*\s*[:：]\s*(.*?)\s*$")

# Old AI reading line: a one-line blockquote holding a single markdown link.
_LEGACY_AI_READING_RE = re.compile(r"^>[^\[]*\[([^\]]*)\]\(([^)]+)\)\s*$")

#: Link text of the old subgroup AI reading line.
LEGACY_AI_READING_TITLE = "让 AI 带你读完这个系列"


class LegacyQuoteKeyEnum(str, enum.Enum):
    """Field names of the old metadata blockquote."""

    # fmt: off
    topic = "主题"  #: Becomes ``description``.
    author = "作者"  #: Becomes ``author`` (blogs only).
    update_at = "更新时间"  #: Becomes ``created_at`` and ``updated_at``.
    link = "本文链接"  #: Dropped: derived from ``blog_id`` at build time.
    # fmt: on


class MigrateLevelEnum(str, enum.Enum):
    """Which kind of README a migration item is."""

    subgroup = "subgroup"
    blog = "blog"


@dataclasses.dataclass(frozen=True)
class MigrateItem:
    """One README that is in the old format and gets migrated."""

    # fmt: off
    path: Path  #: The README.md.
    level: MigrateLevelEnum  #: Subgroup or blog.
    # fmt: on


@dataclasses.dataclass(frozen=True)
class MigrateReport:
    """Return value of :func:`migrate_metadata`."""

    # fmt: off
    real_run: bool  #: Whether files were written.
    scanned: int  #: Subgroup and blog READMEs looked at.
    migrated: list[MigrateItem]  #: READMEs in the old format.
    # fmt: on


def _split_legacy_quote(body: str) -> tuple[dict[str, str], str] | None:
    """
    Split the old metadata blockquote off the start of the body.

    :returns: ``(fields, rest_of_body)``, or ``None`` if the body does not
        start with an old metadata blockquote.
    """
    lines = body.splitlines(keepends=True)
    i = 0
    while i < len(lines) and lines[i].strip() == "":
        i += 1
    start = i
    fields: dict[str, str] = {}
    while i < len(lines) and lines[i].lstrip().startswith(">"):
        m = _LEGACY_FIELD_RE.match(lines[i].strip())
        if m:
            fields.setdefault(m.group(1).strip(), m.group(2))
        i += 1
    if i == start or not fields:
        return None
    return fields, "".join(lines[i:])


def _drop_legacy_ai_reading(body: str) -> str:
    """Remove the old AI reading line that sat right above ``## 文章目录``."""
    lines = body.splitlines(keepends=True)
    heading = f"## {INDEX_PAGE_TOC_HEADING}"
    for idx, line in enumerate(lines):
        if line.strip() == heading:
            break
    else:
        idx = len(lines)
    j = idx - 1
    while j >= 0 and lines[j].strip() == "":
        j -= 1
    if j < 0:
        return body
    m = _LEGACY_AI_READING_RE.match(lines[j].strip())
    if m is None:
        return body
    title, url = m.group(1), m.group(2)
    if title != LEGACY_AI_READING_TITLE and not url.startswith(AI_READER_BASE_URL):
        return body
    # Drop the line and the blank lines before it, keep one blank line.
    k = j
    while k > 0 and lines[k - 1].strip() == "":
        k -= 1
    return "".join(lines[:k]) + "\n" + "".join(lines[j + 1 :])


def migrate_text(text: str, level: MigrateLevelEnum) -> str | None:
    """
    Convert one README from the old format.

    :returns: the new text, or ``None`` if ``text`` is not in the old format,
        or if its front matter is not valid YAML (fix that by hand first).
    """
    raw = _parse_raw(text)
    if raw.frontmatter_error is not None:
        # Composing a new front matter would drop the unreadable one.
        return None
    split = _split_legacy_quote(raw.body)
    if split is None:
        return None
    quote, rest = split
    if level is MigrateLevelEnum.subgroup:
        rest = _drop_legacy_ai_reading(rest)

    fm = dict(raw.frontmatter or {})
    values: dict[str, str] = {}
    if LegacyQuoteKeyEnum.topic.value in quote:
        values[MetadataKeyEnum.description.value] = quote[
            LegacyQuoteKeyEnum.topic.value
        ]
    if LegacyQuoteKeyEnum.update_at.value in quote:
        day = quote[LegacyQuoteKeyEnum.update_at.value]
        values[MetadataKeyEnum.created_at.value] = day
        values[MetadataKeyEnum.updated_at.value] = day
    if level is MigrateLevelEnum.blog and LegacyQuoteKeyEnum.author.value in quote:
        values[MetadataKeyEnum.author.value] = quote[LegacyQuoteKeyEnum.author.value]
    for key, value in values.items():
        if fm.get(key) in (None, ""):
            fm[key] = value

    # Compose a new-format draft, then let parse + emit normalize it.
    lines = [FRONTMATTER_DELIMITER]
    blog_id = fm.get(MetadataKeyEnum.blog_id.value)
    lines.append(
        f"{MetadataKeyEnum.blog_id.value}: {'' if blog_id is None else blog_id}"
    )
    for key in MetadataKeyEnum:
        if key is MetadataKeyEnum.blog_id or key.value not in fm:
            continue
        value = fm[key.value]
        if hasattr(value, "isoformat"):
            value = value.isoformat()
        escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'{key.value}: "{escaped}"')
    lines.append(FRONTMATTER_DELIMITER)
    draft = "\n".join(lines) + "\n\n" + f"# {raw.h1_raw or ''}\n" + rest

    if level is MigrateLevelEnum.subgroup:
        return emit_subgroup(parse_subgroup(draft))
    return emit_blog(parse_blog(draft))


def _iter_readmes(dir_blogs: Path) -> list[tuple[Path, MigrateLevelEnum]]:
    """Every subgroup and blog README.md, in folder order."""
    items: list[tuple[Path, MigrateLevelEnum]] = []
    for group_dir in sorted(p for p in dir_blogs.iterdir() if is_valid_group_dir(p)):
        for sg_dir in sorted(p for p in group_dir.iterdir() if is_valid_group_dir(p)):
            readme = sg_dir / "README.md"
            if readme.is_file():
                items.append((readme, MigrateLevelEnum.subgroup))
            for blog_dir in sorted(p for p in sg_dir.iterdir() if is_valid_blog_dir(p)):
                readme = blog_dir / "README.md"
                if readme.is_file():
                    items.append((readme, MigrateLevelEnum.blog))
    return items


def migrate_metadata(
    dir_blogs: Path | None = None,
    real_run: bool = False,
    verbose: bool = False,
) -> MigrateReport:
    """
    Move the old metadata blockquote of every subgroup and blog README into
    the YAML front matter.

    :param dir_blogs: the blog source directory, default ``PathEnum.dir_blogs``.
    :param real_run: default ``False`` (dry-run, no file is written).
    :param verbose: print each file to stderr.
    """
    if dir_blogs is None:
        dir_blogs = path_enum.dir_blogs
    readmes = _iter_readmes(dir_blogs)
    migrated: list[MigrateItem] = []
    with logger.disabled(disable=not verbose):
        logger.ruler(f"🚚 Migrate metadata to front matter (real_run={real_run})")
        for path, level in readmes:
            new_text = migrate_text(path.read_text(encoding="utf-8"), level)
            if new_text is None:
                logger.info(f"  ✅ {path}")
                continue
            logger.info(f"  ✏️  {path}")
            migrated.append(MigrateItem(path=path, level=level))
            if real_run:
                path.write_text(new_text, encoding="utf-8")
        action = "migrated" if real_run else "dry-run: would migrate"
        logger.info(f"📝 {action} {len(migrated)} of {len(readmes)} files")
    return MigrateReport(real_run=real_run, scanned=len(readmes), migrated=migrated)

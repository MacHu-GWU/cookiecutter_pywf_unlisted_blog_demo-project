# -*- coding: utf-8 -*-

"""
Blog build pipeline: mirror the markdown sources under ``blogs/`` into the
R2 bucket's output layout.

Built on the three-level model (Group / SubGroup / Blog) and the structured
scan of :mod:`.scanner`. Both Blog and SubGroup levels are built (each takes
part when it has a blog_id).

Output: under :attr:`cookiecutter_pywf_unlisted_blog_demo.paths.PathEnum.dir_tmp_blogs`,
one ``<blog_id>/`` subdirectory per blog, holding an ``index.html`` plus copies
of every image **in the same directory** as the markdown source
(``.png / .jpg / .jpeg / .gif / .webp / .svg``).

The whole ``dir_tmp_blogs`` maps one to one onto the R2 bucket prefix, ready to
``publish`` as is.

The build checks only one thing: the ``blog_id`` field must be VALID. Whether
other fields (主题 / H1 / links / 作者 / 更新时间) comply is irrelevant to the
build.

Design and constraints (see ``docs/source/04-Design``):

- ``real_run=True`` clears ``dir_tmp_blogs`` and rebuilds it, so no orphans from
  the previous run linger in the output. Dry-run leaves the output directory
  alone and only validates and lists the files that would be rendered.
- A duplicate ``blog_id`` always **fails fast** with ``ValueError`` (a hard
  contract, regardless of ``skip_invalid``).
- Files without a VALID ``blog_id`` follow ``skip_invalid`` (default True: skip
  silently; False: fail fast). Run ``repair-blog-ids --real-run`` to assign
  them IDs.
- Rendering is CPU-bound (Markdown parsing + Pygments highlighting), so multiple
  files are rendered in parallel with ``ProcessPoolExecutor``; ``workers=1``
  forces serial mode for debugging.
- ``verbose=True`` logs progress (scan / skip / render) via :mod:`.logger`;
  the default False is silent.
"""

from __future__ import annotations

import dataclasses
import os
import shutil
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

from .constants import COPYABLE_SOURCE_EXTS
from .constants import PUBLIC_HTML_SUFFIX
from .logger import logger
from .models import DocField
from .models import FieldStatusEnum
from .paths import path_enum
from .renderer import render_markdown_to_html
from .scanner import list_blogs


# Extensions copied along with the markdown source into the output
# ``<blog_id>/`` directory. Case-insensitive; files are copied as is, with no
# format conversion, compression, or renaming.
# This set is :data:`ALLOWED_PUBLIC_FILE_EXTS` (used by :mod:`.publisher`) minus
# ``.html``, so what the builder copies and what the publisher uploads never
# drift apart (otherwise a ``.jpeg`` in a source directory would be copied by
# build, blocked by publish, and end up a dead link).
# ``.html`` goes by a file-name suffix convention instead of the extension; see
# :func:`is_copyable_asset`.
_COPYABLE_EXTS = COPYABLE_SOURCE_EXTS


def is_copyable_asset(path: Path) -> bool:
    """
    Decide whether a file in a blog source directory is copied to the output
    directory.

    Two independent channels:

    1. The extension is in :data:`_COPYABLE_EXTS` (images and ``.py``
       attachments), case-insensitive.
    2. A hand-written HTML side page whose file name ends with
       :data:`PUBLIC_HTML_SUFFIX`.

    Nothing else is copied. In particular, an ``.html`` without that suffix is
    kept out — it is usually a local preview or a saved web page, not something
    the author means to publish.
    """
    if path.suffix.lower() == ".html":
        return path.name.lower().endswith(PUBLIC_HTML_SUFFIX)
    return path.suffix.lower() in _COPYABLE_EXTS


@dataclasses.dataclass(frozen=True)
class BuiltBlog:
    """Record of one blog that was built (or, in dry-run, would be built)."""

    # fmt: off
    md_path: Path
    blog_id: str
    out_dir: Path
    # fmt: on


@dataclasses.dataclass(frozen=True)
class SkippedBlog:
    """A ``.md`` file silently skipped under ``skip_invalid=True``, with the reason."""

    # fmt: off
    md_path: Path
    reason: str
    # fmt: on


@dataclasses.dataclass(frozen=True)
class BuildReport:
    """Return value of :func:`build_all_blogs`, for reporting and assertions by
    callers (CLI / tests)."""

    # fmt: off
    built: list[BuiltBlog]
    skipped: list[SkippedBlog]
    # fmt: on


def build_one_blog(md_path: Path, blog_id: str, dir_built_root: Path) -> BuiltBlog:
    """
    Render one blog and write its HTML and images to the output directory.

    :func:`build_all_blogs` calls this in worker processes, and it assumes:

    - ``md_path`` is a buildable blog (the caller already checked it with
      :func:`_classify_md`).
    - ``blog_id`` matches the frontmatter (the caller extracted and
      deduplicated it).
    - ``dir_built_root`` exists.

    Output layout: ``dir_built_root / blog_id / index.html`` plus copies of all
    asset files in the markdown's directory (images, ``.py`` attachments, and
    hand-written ``-viz.html`` side pages; see :func:`is_copyable_asset` for the
    rule; file names are kept).
    """
    content = md_path.read_text(encoding="utf-8")
    html = render_markdown_to_html(content)

    dir_blog_out = dir_built_root / blog_id
    dir_blog_out.mkdir(parents=True, exist_ok=True)
    (dir_blog_out / "index.html").write_text(html, encoding="utf-8")

    for entry in md_path.parent.iterdir():
        if entry.is_file() and is_copyable_asset(entry):
            shutil.copy2(entry, dir_blog_out / entry.name)

    return BuiltBlog(md_path=md_path, blog_id=blog_id, out_dir=dir_blog_out)


def build_all_blogs(
    dir_blogs: Path | None = None,
    dir_built: Path | None = None,
    workers: int | None = None,
    skip_invalid: bool = True,
    real_run: bool = False,
    verbose: bool = False,
) -> BuildReport:
    """
    Scan every ``.md`` file under ``dir_blogs``, render them in parallel, and
    write the output to ``dir_built``.

    Flow: clear the output directory (real_run only) → scan every ``.md`` →
    decide buildability with :func:`_classify_md` → fail fast on duplicate
    ``blog_id`` → render in parallel (real_run only).

    :param dir_blogs: source directory, defaults to :attr:`PathEnum.dir_blogs`.
    :param dir_built: output directory, defaults to
        :attr:`PathEnum.dir_tmp_blogs`. Cleared when ``real_run=True``; dry-run
        leaves it alone.
    :param workers: number of worker processes; ``None`` uses
        ``os.cpu_count()``, ``1`` forces serial mode.
    :param skip_invalid: defaults to ``True``: unbuildable ``.md`` files are
        skipped silently. With ``False``, the first unbuildable file raises
        ``ValueError``.
    :param real_run: defaults to ``False``, i.e. dry-run: validate only, write no
        output. Only ``True`` clears and renders.
    :param verbose: defaults to ``False`` (silent). ``True`` logs progress (scan /
        skip / render) to :mod:`.logger`.

    :returns: :class:`BuildReport`, with the built list and the skipped list.

    :raises ValueError: a duplicate ``blog_id``, or ``skip_invalid=False`` and
        an unbuildable file exists.
    """
    with logger.disabled(disable=not verbose):
        return _build_all_blogs_impl(
            dir_blogs=dir_blogs,
            dir_built=dir_built,
            workers=workers,
            skip_invalid=skip_invalid,
            real_run=real_run,
        )


def _classify_blogs(
    dir_blogs: Path,
    dir_built: Path,
    skip_invalid: bool,
) -> tuple[list[tuple[Path, str]], list[SkippedBlog]]:
    """Scan every Blog directory and split them by blog_id status into
    buildable and skipped.

    :returns: ``(valid, skipped)`` — each valid item is ``(md_path, blog_id)``.
    :raises ValueError: when ``skip_invalid=False`` and an unbuildable file
        exists.
    """
    scan_result = list_blogs(dir_blogs=dir_blogs, valid_only=False)
    # Collect every (path, blog_id_field) to build: Blog level + SubGroup level
    all_entries: list[tuple[str, DocField]] = []
    for _, _, blog in scan_result.flatten():
        all_entries.append((blog.path, blog.doc.metadata.blog_id))
    for g in scan_result.groups:
        for sg in g.subgroups:
            all_entries.append((sg.subgroup.path, sg.subgroup.doc.metadata.blog_id))
    logger.info(f"🔍 found {len(all_entries)} blog directories")

    valid: list[tuple[Path, str]] = []
    skipped: list[SkippedBlog] = []
    for entry_path, bid_field in all_entries:
        md_path = Path(entry_path) / "README.md"
        if bid_field.is_valid:
            valid.append((md_path, bid_field.value))
            logger.info(
                f"  ✅ {md_path}  →  🌐 {dir_built / bid_field.value / 'index.html'}"
            )
        else:
            if bid_field.status == FieldStatusEnum.MISSING:
                reason = (
                    "no `blog_id` in YAML frontmatter; "
                    "run `repair-blog-ids --real-run` to assign one"
                )
            else:
                reason = f"invalid blog_id {bid_field.raw!r}: {bid_field.error}"
            if skip_invalid:
                skipped.append(SkippedBlog(md_path=md_path, reason=reason))
                logger.info(f"  ⏭️  {md_path}: {reason}")
            else:
                raise ValueError(f"{md_path}: {reason}")
    return valid, skipped


def _check_duplicate_ids(valid: list[tuple[Path, str]]) -> None:
    """Check for duplicate blog_ids and fail fast with ValueError if any."""
    by_id: dict[str, list[Path]] = {}
    for md_path, blog_id in valid:
        by_id.setdefault(blog_id, []).append(md_path)
    duplicates = {bid: ps for bid, ps in by_id.items() if len(ps) > 1}
    if duplicates:
        lines = ["duplicate blog_id detected:"]
        for bid, ps in duplicates.items():
            lines.append(f"  blog_id={bid!r}:")
            for p in ps:
                lines.append(f"    - {p}")
        raise ValueError("\n".join(lines))


def _render_blogs(
    valid: list[tuple[Path, str]],
    dir_built: Path,
    workers: int | None,
) -> list[BuiltBlog]:
    """Render all buildable blogs in parallel (or serially) and return the build records."""
    md_paths = [p for p, _ in valid]
    blog_ids = [bid for _, bid in valid]

    if workers is None:
        workers = os.cpu_count() or 1
    logger.info(f"🛠️  rendering {len(valid)} blogs with {workers} workers")

    if workers <= 1 or len(valid) <= 1:
        built = [
            build_one_blog(p, bid, dir_built) for p, bid in zip(md_paths, blog_ids)
        ]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            built = list(ex.map(build_one_blog, md_paths, blog_ids, repeat(dir_built)))

    for b in built:
        logger.info(f"  🖼️  {b.blog_id}  →  {b.out_dir}")
    return built


def _build_all_blogs_impl(
    dir_blogs: Path | None,
    dir_built: Path | None,
    workers: int | None,
    skip_invalid: bool,
    real_run: bool,
) -> BuildReport:
    if dir_blogs is None:
        dir_blogs = path_enum.dir_blogs
    if dir_built is None:
        dir_built = path_enum.dir_tmp_blogs

    logger.ruler(f"🏗️  Build all blogs (real_run={real_run})")
    logger.info(f"📂 scanning {dir_blogs}")

    # === 1. Clear the output directory (real_run only) ===
    if real_run:
        if dir_built.exists():
            shutil.rmtree(dir_built)
        dir_built.mkdir(parents=True, exist_ok=True)
        logger.info(f"🧹 cleared {dir_built}")

    # === 2. Scan + classify ===
    valid, skipped = _classify_blogs(dir_blogs, dir_built, skip_invalid)

    # === 3. Duplicate blog_id check ===
    _check_duplicate_ids(valid)

    # === 4. Render ===
    if not valid:
        logger.info("⚪ nothing buildable found")
        return BuildReport(built=[], skipped=skipped)

    if not real_run:
        built = [
            BuiltBlog(md_path=p, blog_id=bid, out_dir=dir_built / bid)
            for p, bid in valid
        ]
        logger.info(
            f"📝 dry-run: {len(built)} would be rendered, {len(skipped)} skipped"
        )
        return BuildReport(built=built, skipped=skipped)

    built = _render_blogs(valid, dir_built, workers)
    logger.info(f"🎉 done: built={len(built)}, skipped={len(skipped)}")
    return BuildReport(built=built, skipped=skipped)

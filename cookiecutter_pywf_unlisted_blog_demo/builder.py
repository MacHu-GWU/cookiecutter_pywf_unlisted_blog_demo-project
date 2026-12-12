# -*- coding: utf-8 -*-

"""
Blog build pipeline: mirror the markdown sources under ``blogs/`` into the
R2 bucket's output layout.

Built on the three-level model (Group / SubGroup / Blog) and the structured
scan of :mod:`.scanner`. Both Blog and SubGroup levels are built (each takes
part when it has a blog_id).

Output: under :attr:`cookiecutter_pywf_unlisted_blog_demo.paths.PathEnum.dir_tmp_blogs`,
one ``<blog_id>/`` subdirectory per page, holding:

- ``index.html``: the rendered page, with the generated header (meta line,
  buttons, AI reader link, see :mod:`.page`) after the H1;
- ``index.md``: the source ``README.md`` without its local link line, for AI
  readers (on a subgroup, with the 文章目录 regenerated, see below);
- copies of the assets in the same directory as the source (see
  :func:`~.utils.is_copyable_asset`).

Next to the page folders there are at most two more folders. The private
search page, ``<search_slug>/index.html``, written only when a search slug is
configured (:mod:`.search_page`; the one page that lists every other page,
protected only by its unguessable slug). And
``_vendor/`` (:data:`~.constants.VENDOR_DIRNAME`): when any built page has a
mermaid diagram, the build writes the vendored mermaid.js there, at
:data:`~.constants.MERMAID_VENDOR_PATH`. It holds nothing about any post.

A subgroup's ``## 文章目录`` is rendered at build time from the same selection
as its AI reader prompt (:func:`~.update_subgroup.select_toc_blogs`), so the
two lists on a published page always agree, whatever the README holds.

Draft posts (``draft: true``) are not built; they are listed in
:attr:`BuildReport.drafts`. A real build also writes the build manifest
(:mod:`.build_manifest`) that ``publish`` and ``delete-orphans`` check.

The build needs the public ``domain`` and ``prefix``: the page header and the
AI reader prompts carry absolute links.

The whole ``dir_tmp_blogs`` maps one to one onto the R2 bucket prefix, ready to
``publish`` as is.

The build requires only one thing: the ``blog_id`` field must be VALID. Other
front matter fields are shown on the page when VALID and left out otherwise;
``check`` is where they are enforced.

Design and constraints:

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
import hashlib
import importlib.resources
import os
import shutil
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

from .ai_reader import build_blog_ai_reader_url
from .ai_reader import build_subgroup_ai_reader_url
from .constants import INDEX_HTML_FILENAME
from .constants import MERMAID_VENDOR_PATH
from .constants import RAW_MD_FILENAME
from .logger import logger
from .models import BaseMetadata
from .models import DocField
from .models import FieldStatusEnum
from .models import Link
from .page import PageKindEnum
from .page import PageSpec
from .page import render_head_html
from .page import render_page_header_html
from .paths import path_enum
from .renderer import render_markdown_to_html
from .search_page import SEARCH_SLUG_LENGTH
from .search_page import collect_search_entries
from .search_page import is_valid_search_slug
from .search_page import write_search_page
from .scanner import list_blogs
from .update_subgroup import select_toc_blogs
from .local_link import strip_local_link
from .local_link import sync_local_link
from .llms_txt import write_llms_txt
from .utils import build_blog_md_url
from .utils import build_blog_url
from .utils import is_copyable_asset
from .build_manifest import BuiltObject
from .build_manifest import hash_file
from .build_manifest import write_build_manifest
from .emitter import emit_subgroup
from .parser import parse_subgroup
from .update_subgroup import build_toc_links


_MERMAID_JS = importlib.resources.files(__package__).joinpath(
    "static", "mermaid.min.js"
)


@dataclasses.dataclass(frozen=True)
class BuiltBlog:
    """Record of one blog that was built (or, in dry-run, would be built)."""

    # fmt: off
    md_path: Path
    blog_id: str
    out_dir: Path
    objects: list[BuiltObject] = dataclasses.field(default_factory=list)  # files written, hashed by the worker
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
    link_updated: list[Path] = dataclasses.field(default_factory=list)  # local link changed
    llms_txt_updated: list[Path] = dataclasses.field(default_factory=list)  # llms*.txt changed
    drafts: list[Path] = dataclasses.field(default_factory=list)  # draft posts, not built
    search_entries: int = 0  # pages in the private search page (0: none written)
    # fmt: on


def build_one_blog(md_path: Path, spec: PageSpec, dir_built_root: Path) -> BuiltBlog:
    """
    Render one page and write it, its raw markdown and its assets to the
    output directory.

    :func:`build_all_blogs` calls this in worker processes, and it assumes:

    - ``md_path`` is a buildable page (the caller already checked its
      ``blog_id``).
    - ``spec.blog_id`` matches the front matter (the caller extracted and
      deduplicated it).
    - ``dir_built_root`` exists.

    Output layout: ``dir_built_root / blog_id / index.html``, ``index.md`` (the
    source without its local link line, see :mod:`.local_link`), plus copies of all asset files in the
    markdown's directory (images, ``.py`` attachments, and hand-written
    ``-viz.html`` side pages; see :func:`is_copyable_asset` for the rule; file
    names are kept). Other ``.md`` files next to the source, such as
    ``_plan.md``, are never copied.

    Each file is hashed (MD5, the R2 ETag) as it is written, in the worker:
    :attr:`BuiltBlog.objects`, with ``source`` set to the absolute
    ``md_path`` (the caller makes it relative).
    """
    # The local link line is for the person with the source file only.
    content = strip_local_link(md_path.read_text(encoding="utf-8"))
    if spec.toc is not None:
        content = _render_toc(content, spec.toc)
    html = render_markdown_to_html(
        content,
        header_html=render_page_header_html(spec),
        head_html=render_head_html(spec),
    )

    dir_blog_out = dir_built_root / spec.blog_id
    dir_blog_out.mkdir(parents=True, exist_ok=True)
    objects: list[BuiltObject] = []

    def record(name: str, data: bytes) -> None:
        objects.append(
            BuiltObject(
                key=f"{spec.blog_id}/{name}",
                source=str(md_path),
                blog_id=spec.blog_id,
                md5=hashlib.md5(data).hexdigest(),
                size=len(data),
            )
        )

    for name, text in ((INDEX_HTML_FILENAME, html), (RAW_MD_FILENAME, content)):
        data = text.encode("utf-8")
        (dir_blog_out / name).write_bytes(data)
        record(name, data)

    for entry in sorted(md_path.parent.iterdir()):
        if entry.is_file() and is_copyable_asset(entry):
            shutil.copy2(entry, dir_blog_out / entry.name)
            record(entry.name, entry.read_bytes())

    return BuiltBlog(
        md_path=md_path,
        blog_id=spec.blog_id,
        out_dir=dir_blog_out,
        objects=sorted(objects, key=lambda o: o.key),
    )


def _render_toc(content: str, toc: list[Link]) -> str:
    """A subgroup README with its 文章目录 replaced by ``toc``, as ``update-subgroup`` would write it."""
    doc = parse_subgroup(content)
    toc_field = DocField(status=FieldStatusEnum.VALID, raw="", value=toc)
    new_prop = doc.prop.model_copy(update={"toc": toc_field})
    return emit_subgroup(doc.model_copy(update={"prop": new_prop}))


def build_all_blogs(
    domain: str,
    prefix: str,
    dir_blogs: Path | None = None,
    dir_built: Path | None = None,
    workers: int | None = None,
    skip_invalid: bool = True,
    real_run: bool = False,
    verbose: bool = False,
    dir_llms_txt: Path | None = None,
    search_slug: str = "",
    github_repo_url: str = "",
) -> BuildReport:
    """
    Scan every ``.md`` file under ``dir_blogs``, render them in parallel, and
    write the output to ``dir_built``.

    Flow: clear the output directory (real_run only) → scan every ``.md`` →
    decide buildability with :func:`_classify_md` → fail fast on duplicate
    ``blog_id`` → write the local link line of each buildable source README
    with :func:`~.local_link.sync_local_link` (real_run only; a dry run lists
    the files it would change) → write the local ``llms.txt`` and
    ``llms-full.txt`` with :func:`~.llms_txt.write_llms_txt` (same rule) →
    render in parallel → write the shared vendor files a page needs (both
    real_run only).

    :param domain: public domain, for the absolute links on each page.
    :param prefix: public URL prefix, for the absolute links on each page.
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
    :param dir_llms_txt: where ``llms.txt`` and ``llms-full.txt`` go, defaults
        to :func:`~.llms_txt.default_dir_llms_txt` of ``dir_blogs``. Never
        inside ``dir_built``: they are not published.
    :param search_slug: when set, a real build also writes the private search
        page to ``dir_built/<search_slug>/index.html`` (:mod:`.search_page`).
        It must be valid (:func:`~.search_page.is_valid_search_slug`), checked
        before anything is written. ``""`` writes no search page.
    :param github_repo_url: GitHub URL of the repo, for the source links on
        the search page; ``""`` shows the paths without links.

    :returns: :class:`BuildReport`, with the built list and the skipped list.

    :raises ValueError: a duplicate ``blog_id``, or ``skip_invalid=False`` and
        an unbuildable file exists.
    """
    with logger.disabled(disable=not verbose):
        return _build_all_blogs_impl(
            domain=domain,
            prefix=prefix,
            dir_blogs=dir_blogs,
            dir_built=dir_built,
            workers=workers,
            skip_invalid=skip_invalid,
            real_run=real_run,
            dir_llms_txt=dir_llms_txt,
            search_slug=search_slug,
            github_repo_url=github_repo_url,
        )


def _date_text(field: DocField) -> str:
    return field.value.isoformat() if field.is_valid else ""


def _text(field: DocField) -> str:
    return field.value if field.is_valid else ""


def _make_spec(
    kind: PageKindEnum,
    blog_id: str,
    metadata: BaseMetadata,
    h1: DocField,
    domain: str,
    prefix: str,
    articles: list[Link] | None = None,
    toc: list[Link] | None = None,
) -> PageSpec:
    """Everything the page header needs, computed in the main process."""
    md_url = build_blog_md_url(blog_id=blog_id, domain=domain, prefix=prefix)
    if kind is PageKindEnum.subgroup:
        ai_reader_url = build_subgroup_ai_reader_url(articles or [])
    else:
        ai_reader_url = build_blog_ai_reader_url(md_url)
    return PageSpec(
        kind=kind,
        blog_id=blog_id,
        page_url=build_blog_url(blog_id=blog_id, domain=domain, prefix=prefix),
        md_url=md_url,
        ai_reader_url=ai_reader_url,
        title=_text(h1),
        description=_text(metadata.description),
        author=_text(getattr(metadata, "author", DocField())),
        created_at=_date_text(metadata.created_at),
        updated_at=_date_text(metadata.updated_at),
        toc=toc,
    )


def _classify_blogs(
    dir_blogs: Path,
    dir_built: Path,
    domain: str,
    prefix: str,
    skip_invalid: bool,
) -> tuple[list[tuple[Path, PageSpec]], list[SkippedBlog], list[Path]]:
    """Scan every Blog and SubGroup and split them into buildable, skipped
    (bad blog_id) and drafts.

    :returns: ``(valid, skipped, drafts)`` — each valid item is ``(md_path, spec)``.
    :raises ValueError: when ``skip_invalid=False`` and an unbuildable file
        exists.
    """
    scan_result = list_blogs(dir_blogs=dir_blogs, valid_only=False)
    # (path, blog_id field, kind, metadata, h1 field, AI reader articles, toc)
    # for every page: Blog level + SubGroup level
    entries: list[
        tuple[
            str,
            DocField,
            PageKindEnum,
            BaseMetadata,
            DocField,
            list[Link] | None,
            list[Link] | None,
        ]
    ] = []
    drafts: list[Path] = []
    for _, _, blog in scan_result.flatten():
        if blog.doc.metadata.is_draft:
            md_path = Path(blog.path) / "README.md"
            drafts.append(md_path)
            logger.info(f"  📝 draft, not built: {md_path}")
            continue
        entries.append(
            (
                blog.path,
                blog.doc.metadata.blog_id,
                PageKindEnum.blog,
                blog.doc.metadata,
                blog.doc.prop.h1,
                None,
                None,
            )
        )
    for g in scan_result.groups:
        for sg in g.subgroups:
            # The AI reader and the 文章目录 of a subgroup list the same posts.
            articles = [
                Link(
                    title=b.doc.prop.h1.value,
                    url=build_blog_md_url(
                        blog_id=b.doc.metadata.blog_id.value,
                        domain=domain,
                        prefix=prefix,
                    ),
                )
                for b in select_toc_blogs(sg.blogs)
            ]
            toc = build_toc_links(sg.blogs, domain=domain, prefix=prefix)
            entries.append(
                (
                    sg.subgroup.path,
                    sg.subgroup.doc.metadata.blog_id,
                    PageKindEnum.subgroup,
                    sg.subgroup.doc.metadata,
                    sg.subgroup.doc.prop.h1,
                    articles,
                    toc,
                )
            )
    logger.info(f"🔍 found {len(entries)} blog directories")

    valid: list[tuple[Path, PageSpec]] = []
    skipped: list[SkippedBlog] = []
    for entry_path, bid_field, kind, metadata, h1, articles, toc in entries:
        md_path = Path(entry_path) / "README.md"
        if bid_field.is_valid:
            spec = _make_spec(
                kind, bid_field.value, metadata, h1, domain, prefix, articles, toc
            )
            valid.append((md_path, spec))
            logger.info(
                f"  ✅ {md_path}  →  🌐 {dir_built / bid_field.value / INDEX_HTML_FILENAME}"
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
    return valid, skipped, drafts


def _check_duplicate_ids(valid: list[tuple[Path, PageSpec]]) -> None:
    """Check for duplicate blog_ids and fail fast with ValueError if any."""
    by_id: dict[str, list[Path]] = {}
    for md_path, spec in valid:
        by_id.setdefault(spec.blog_id, []).append(md_path)
    duplicates = {bid: ps for bid, ps in by_id.items() if len(ps) > 1}
    if duplicates:
        lines = ["duplicate blog_id detected:"]
        for bid, ps in duplicates.items():
            lines.append(f"  blog_id={bid!r}:")
            for p in ps:
                lines.append(f"    - {p}")
        raise ValueError("\n".join(lines))


def _render_blogs(
    valid: list[tuple[Path, PageSpec]],
    dir_built: Path,
    workers: int | None,
) -> list[BuiltBlog]:
    """Render all buildable blogs in parallel (or serially) and return the build records."""
    md_paths = [p for p, _ in valid]
    specs = [spec for _, spec in valid]

    if workers is None:
        workers = os.cpu_count() or 1
    logger.info(f"🛠️  rendering {len(valid)} blogs with {workers} workers")

    if workers <= 1 or len(valid) <= 1:
        built = [build_one_blog(p, spec, dir_built) for p, spec in zip(md_paths, specs)]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            built = list(ex.map(build_one_blog, md_paths, specs, repeat(dir_built)))

    for b in built:
        logger.info(f"  🖼️  {b.blog_id}  →  {b.out_dir}")
    return built


def _collect_objects(
    dir_built: Path,
    dir_blogs: Path,
    built: list[BuiltBlog],
    extra_paths: list[Path],
) -> list[BuiltObject]:
    """
    Merge what the workers hashed with the files the main process wrote
    (vendor file, search page), for the manifest: page files sorted by source
    path (the folder order of ``blogs/``) then key, the others last.
    """
    dir_root = dir_blogs.parent
    objects = [
        dataclasses.replace(o, source=Path(o.source).relative_to(dir_root).as_posix())
        for b in built
        for o in b.objects
    ]
    objects.sort(key=lambda o: (o.source, o.key))
    for path in extra_paths:
        md5, size = hash_file(path)
        key = path.relative_to(dir_built).as_posix()
        objects.append(BuiltObject(key=key, source="", blog_id="", md5=md5, size=size))
    return objects


def _write_vendor_files(dir_built: Path, built: list[BuiltBlog]) -> Path | None:
    """
    Copy the vendored mermaid.js to ``dir_built`` /
    :data:`~.constants.MERMAID_VENDOR_PATH` when at least one built page loads
    it. Returns the written path, or ``None`` when no page has a diagram.
    """
    needed = any(
        MERMAID_VENDOR_PATH
        in (b.out_dir / INDEX_HTML_FILENAME).read_text(encoding="utf-8")
        for b in built
    )
    if not needed:
        return None
    path = dir_built / MERMAID_VENDOR_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_MERMAID_JS.read_bytes())
    return path


def _build_all_blogs_impl(
    domain: str,
    prefix: str,
    dir_blogs: Path | None,
    dir_built: Path | None,
    workers: int | None,
    skip_invalid: bool,
    real_run: bool,
    dir_llms_txt: Path | None = None,
    search_slug: str = "",
    github_repo_url: str = "",
) -> BuildReport:
    if search_slug and not is_valid_search_slug(search_slug):
        raise ValueError(
            f"ULBLOG_SEARCH_SLUG must be {SEARCH_SLUG_LENGTH} characters of the "
            f"blog_id charset; generate one with `ulblog new-search-slug`."
        )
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
    valid, skipped, drafts = _classify_blogs(
        dir_blogs, dir_built, domain, prefix, skip_invalid
    )

    # === 3. Duplicate blog_id check ===
    _check_duplicate_ids(valid)

    # === 4. Refresh the local link line of each source README ===
    # Local only: build_one_blog strips it from index.html and index.md.
    link_updated = [
        md_path
        for md_path, _ in valid
        if sync_local_link(md_path, domain=domain, prefix=prefix, real_run=real_run)
    ]
    for md_path in link_updated:
        logger.info(f"  🔗 local link refreshed: {md_path}")

    # === 5. Write the local llms.txt / llms-full.txt (never published) ===
    llms_txt_updated = write_llms_txt(
        domain=domain,
        prefix=prefix,
        dir_blogs=dir_blogs,
        dir_out=dir_llms_txt,
        real_run=real_run,
    )
    for path in llms_txt_updated:
        logger.info(f"  📇 llms index refreshed: {path}")

    # === 6. Render ===
    if not real_run:
        built = [
            BuiltBlog(md_path=p, blog_id=spec.blog_id, out_dir=dir_built / spec.blog_id)
            for p, spec in valid
        ]
        logger.info(
            f"📝 dry-run: {len(built)} would be rendered, {len(skipped)} skipped"
        )
        return BuildReport(
            built=built,
            skipped=skipped,
            link_updated=link_updated,
            llms_txt_updated=llms_txt_updated,
            drafts=drafts,
        )

    built = _render_blogs(valid, dir_built, workers) if valid else []
    if not valid:
        logger.info("⚪ nothing buildable found")

    # === 7. Shared vendor files, only when a built page needs them ===
    vendor_path = _write_vendor_files(dir_built, built)
    if vendor_path is not None:
        logger.info(f"  📦 vendor file written: {vendor_path}")
    extra_paths = [vendor_path] if vendor_path is not None else []

    # === 8. The private search page (its path holds the secret slug: not logged) ===
    search_entries = 0
    if search_slug:
        entries = collect_search_entries(
            dir_blogs, domain=domain, prefix=prefix, github_repo_url=github_repo_url
        )
        extra_paths.append(write_search_page(dir_built, search_slug, entries))
        search_entries = len(entries)
        logger.info(f"🔎 search page: on ({search_entries} pages)")
    else:
        logger.info("🔎 search page: off (ULBLOG_SEARCH_SLUG not set)")

    # === 9. Build manifest, checked by publish and delete-orphans ===
    write_build_manifest(
        dir_built=dir_built,
        dir_blogs=dir_blogs,
        domain=domain,
        prefix=prefix,
        skipped=[str(s.md_path) for s in skipped],
        drafts=[str(p) for p in drafts],
        search_slug=search_slug,
        objects=_collect_objects(dir_built, dir_blogs, built, extra_paths),
    )
    logger.info(
        f"🎉 done: built={len(built)}, skipped={len(skipped)}, drafts={len(drafts)}, "
        f"local link refreshed={len(link_updated)}, "
        f"llms index refreshed={len(llms_txt_updated)}"
    )
    return BuildReport(
        built=built,
        skipped=skipped,
        link_updated=link_updated,
        llms_txt_updated=llms_txt_updated,
        drafts=drafts,
        search_entries=search_entries,
    )

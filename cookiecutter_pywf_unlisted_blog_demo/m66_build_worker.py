# -*- coding: utf-8 -*-

"""
Render one page into the build output (the build's process-pool worker).

Layer: L6 local write pipeline. I/O: reads blogs/, writes the build output.
"""

from __future__ import annotations

import dataclasses
import shutil
from pathlib import Path

from .constants import INDEX_HTML_FILENAME
from .constants import RAW_MD_FILENAME
from .m14_files import is_copyable_asset
from .m14_files import md5_of_bytes
from .m22_local_link import strip_local_link
from .m25_rewrite import replace_subgroup_toc
from .m53_page import PageSpec
from .m53_page import render_head_html
from .m53_page import render_page_header_html
from .m54_renderer import render_markdown_to_html
from .m61_build_manifest import BuiltObject


@dataclasses.dataclass(frozen=True)
class BuiltBlog:
    """Record of one blog that was built (or, in dry-run, would be built)."""

    # fmt: off
    md_path: Path
    blog_id: str
    out_dir: Path
    objects: list[BuiltObject] = dataclasses.field(default_factory=list)  # files written, hashed by the worker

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
    source without its local link line, see :mod:`.m22_local_link`), plus copies of all asset files in the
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
        content = replace_subgroup_toc(content, spec.toc)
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
                md5=md5_of_bytes(data),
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

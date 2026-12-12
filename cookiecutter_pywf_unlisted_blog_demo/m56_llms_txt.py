# -*- coding: utf-8 -*-

"""
The local llms.txt index of every page, for the ``ulblog-search`` skill.

Layer: L5 page artifacts. I/O: reads blogs/, writes the skill folder.

The local llms.txt index of every page, for the ``ulblog-search`` skill.

The build writes two files into the skill folder,
``<project>/.claude/skills/ulblog-search/`` (the folder next to ``blogs/``):

- ``llms.txt``: one line per subgroup (series).
- ``llms-full.txt``: one line per subgroup, with its posts indented below it.

Each line is ``- <blog_id> <H1> | <description>`` (``|``, not ``:``, as
an H1 often holds a colon). The public URL template is
written once in the header, so the lines stay short and the domain lives in
one place. Lines follow the scan order (group, then subgroup, then post folder
name); a group itself has no ``blog_id`` and gets no line. A page without a
valid ``blog_id`` or H1, and a draft post, are left out, as the build skips
them too.

Both files are local only: they list every page, so publishing them would let
one link lead to all the others. They are never written into the build output
and never uploaded to R2.
"""

from __future__ import annotations

import typing as T

from pathlib import Path

from .constants import INDEX_HTML_FILENAME
from .constants import LLMS_FULL_TXT_FILENAME
from .constants import LLMS_TXT_FILENAME
from .constants import LLMS_TXT_SKILL_NAME
from .constants import RAW_MD_FILENAME
from .m31_scanner import Blog
from .m31_scanner import list_blogs
from .m31_scanner import SubGroup


_HEADER = """\
# 博客索引

> 由 `ulblog build` 生成, 不要手改. 只在本地, 不发布.

- 正文 (markdown 原文): https://{domain}/{prefix}/<blog_id>/{raw_md}
- 网页: https://{domain}/{prefix}/<blog_id>/{index_html}

每行一项: `- <blog_id> <标题> | <description>`.
"""

_SCOPE_SUBGROUP = (
    "本文件只列系列 (subgroup). 系列下的每一篇见同目录的 llms-full.txt, "
    "或读系列页的正文, 它的文章目录列出了这个系列的全部文章.\n"
)

_SCOPE_FULL = "本文件列出全部系列 (subgroup), 每个系列的文章缩进在它下面.\n"


def default_dir_llms_txt(dir_blogs: Path) -> Path:
    """
    The skill folder both files go to: ``<dir_blogs>/../.claude/skills/ulblog-search``.
    """
    return dir_blogs.parent / ".claude" / "skills" / LLMS_TXT_SKILL_NAME


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _entry(doc: T.Any) -> str | None:
    """``<blog_id> <H1> | <description>``, or ``None`` if blog_id or H1 is not valid."""
    blog_id = doc.metadata.blog_id
    h1 = doc.prop.h1
    if not (blog_id.is_valid and h1.is_valid):
        return None
    line = f"{blog_id.value} {_one_line(h1.value)}"
    description = doc.metadata.description
    if description.is_valid:
        line += f" | {_one_line(description.value)}"
    return line


def render_llms_txt(
    subgroups: list[tuple[SubGroup, list[Blog]]],
    domain: str,
    prefix: str,
    full: bool,
) -> str:
    """
    Render ``llms.txt`` (``full=False``) or ``llms-full.txt`` (``full=True``).

    :param subgroups: ``(subgroup, its posts)`` pairs in scan order.
    :param domain: public domain, for the URL template in the header.
    :param prefix: public URL prefix, for the URL template in the header.
    """
    header = _HEADER.format(
        domain=domain.strip("/"),
        prefix=prefix.strip("/"),
        raw_md=RAW_MD_FILENAME,
        index_html=INDEX_HTML_FILENAME,
    )
    lines = [header + "\n" + (_SCOPE_FULL if full else _SCOPE_SUBGROUP)]
    for subgroup, blogs in subgroups:
        entry = _entry(subgroup.doc)
        if entry is None:
            continue
        lines.append(f"- {entry}")
        if full:
            for blog in blogs:
                if blog.doc.metadata.is_draft:
                    continue
                blog_entry = _entry(blog.doc)
                if blog_entry is not None:
                    lines.append(f"    - {blog_entry}")
    return "\n".join(lines) + "\n"


def write_llms_txt(
    domain: str,
    prefix: str,
    dir_blogs: Path,
    dir_out: Path | None = None,
    real_run: bool = True,
) -> list[Path]:
    """
    Scan ``dir_blogs`` and write ``llms.txt`` and ``llms-full.txt`` into ``dir_out``.

    A file whose content would not change is left alone.

    :param dir_out: defaults to :func:`default_dir_llms_txt`.
    :param real_run: ``False`` writes nothing and only reports.

    :returns: the files that changed (or would change, on a dry run).
    """
    if dir_out is None:
        dir_out = default_dir_llms_txt(dir_blogs)
    scan_result = list_blogs(dir_blogs=dir_blogs, valid_only=False)
    subgroups = [
        (sg.subgroup, list(sg.blogs)) for g in scan_result.groups for sg in g.subgroups
    ]
    changed: list[Path] = []
    for filename, full in (
        (LLMS_TXT_FILENAME, False),
        (LLMS_FULL_TXT_FILENAME, True),
    ):
        path = dir_out / filename
        text = render_llms_txt(subgroups, domain=domain, prefix=prefix, full=full)
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            continue
        changed.append(path)
        if real_run:
            dir_out.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    return changed

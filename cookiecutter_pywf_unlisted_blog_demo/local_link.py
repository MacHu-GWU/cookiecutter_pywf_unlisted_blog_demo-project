# -*- coding: utf-8 -*-

"""
The local link line: the page's own public link, written into the source
README right below the H1, for the person who opens the file locally::

    # 示例文章一: Markdown 渲染特性一览

    🔗 <https://blogs.example.com/blogs/KiD5drreWe3gqKtd/index.html> <!-- local-link -->

    正文...

It is a CommonMark autolink, so a markdown previewer (Quick Look, VS Code,
Typora, GitHub) shows it clickable, and the HTML comment marker that tags it is
invisible there. It is in the body, not the front matter, because previewers
render front matter values as plain text.

Rules:

- Only :func:`sync_local_link` writes it, and the build calls it on every page
  before rendering, so it follows the current domain and prefix. Never write
  it by hand.
- It is local only: :func:`strip_local_link` removes it before the build
  renders ``index.html`` and writes ``index.md``, so nothing published carries
  it.
- Nothing reads it back: the build always derives the link from ``blog_id``
  and the config.
"""

from __future__ import annotations

import typing as T

from pathlib import Path

import yaml

from .constants import FRONTMATTER_DELIMITER
from .constants import LOCAL_LINK_MARKER
from .constants import LOCAL_LINK_PREFIX
from .constants import MetadataKeyEnum
from .utils import build_blog_url
from .utils import is_valid_blog_id

#: Same bound as the parser: the closing ``---`` must come within this many lines.
_FRONTMATTER_SEARCH_LIMIT = 50


def _frontmatter_close_index(lines: list[str]) -> int | None:
    """Index of the closing ``---`` line, or ``None`` without a front matter block."""
    if not lines or lines[0].rstrip() != FRONTMATTER_DELIMITER:
        return None
    limit = min(len(lines), _FRONTMATTER_SEARCH_LIMIT + 1)
    for i in range(1, limit):
        if lines[i].rstrip() == FRONTMATTER_DELIMITER:
            return i
    return None


def _is_local_link_line(line: str) -> bool:
    return line.rstrip().endswith(LOCAL_LINK_MARKER)


def format_local_link_line(url: str) -> str:
    """The local link line for ``url``, without a trailing newline."""
    return f"{LOCAL_LINK_PREFIX}<{url}> {LOCAL_LINK_MARKER}"


def read_blog_id(text: str) -> str | None:
    """
    The VALID ``blog_id`` from a README's front matter, or ``None`` when there
    is no front matter, it is not a readable YAML mapping, or the ``blog_id`` is
    missing or invalid.
    """
    lines = text.splitlines(keepends=True)
    close = _frontmatter_close_index(lines)
    if close is None:
        return None
    try:
        data: T.Any = yaml.safe_load("".join(lines[1:close]))
    except (yaml.YAMLError, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    blog_id = data.get(MetadataKeyEnum.blog_id.value)
    if blog_id is None:
        return None
    blog_id = str(blog_id)
    return blog_id if is_valid_blog_id(blog_id) else None


def strip_local_link(text: str) -> str:
    """
    ``text`` without its local link lines. One blank line next to each goes
    too (the one after it, else the one before it), so stripping undoes
    :func:`set_local_link`.
    """
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not _is_local_link_line(line):
            out.append(line)
            i += 1
            continue
        if i + 1 < len(lines) and not lines[i + 1].strip():
            i += 2  # the link and the blank line after it
            continue
        if out and not out[-1].strip():
            out.pop()  # the blank line before it
        i += 1
    return "".join(out)


def set_local_link(text: str, url: str) -> str:
    """
    Return ``text`` with exactly one local link line for ``url``, right below
    the H1 and separated from it and from the body by one blank line. Any other
    local link line is removed; the rest of the file is unchanged, except that
    blank lines between the H1 and the body collapse to the one blank line
    after the link.

    ``text`` is returned as is when it has no H1 (the first non-blank line
    after the front matter must be a ``#`` heading): there is nothing to anchor
    the line to.
    """
    lines = strip_local_link(text).splitlines(keepends=True)
    close = _frontmatter_close_index(lines)
    i = 0 if close is None else close + 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i == len(lines) or not lines[i].startswith("# "):
        return text
    h1 = lines[i] if lines[i].endswith("\n") else lines[i] + "\n"
    rest = lines[i + 1 :]
    while rest and not rest[0].strip():
        rest.pop(0)
    new_lines = lines[:i] + [h1, "\n", format_local_link_line(url) + "\n"]
    if rest:
        new_lines += ["\n"] + rest
    return "".join(new_lines)


def sync_local_link(
    md_path: Path,
    domain: str,
    prefix: str,
    real_run: bool = True,
) -> bool:
    """
    Insert or refresh the local link line of one README, right below its H1.

    The URL is built from the file's own ``blog_id`` with
    :func:`~.utils.build_blog_url`. A file without a VALID ``blog_id`` is left
    alone (``repair-blog-ids`` gives it one first).

    :param md_path: a subgroup or blog ``README.md``.
    :param domain: public domain.
    :param prefix: public URL prefix.
    :param real_run: ``False`` only reports whether the file would change.

    :returns: ``True`` when the file changed (or, on a dry run, would change).
    """
    text = md_path.read_text(encoding="utf-8")
    blog_id = read_blog_id(text)
    if blog_id is None:
        return False
    url = build_blog_url(blog_id=blog_id, domain=domain, prefix=prefix)
    new_text = set_local_link(text, url)
    if new_text == text:
        return False
    if real_run:
        md_path.write_text(new_text, encoding="utf-8")
    return True

# -*- coding: utf-8 -*-

"""
The YAML front matter block at the top of a README: find it, strip it.

Layer: L2 document text. I/O: none (pure).

A front matter block opens with ``---`` on the first line and closes with the
next ``---`` line (trailing whitespace ignored) within
:data:`FRONTMATTER_SEARCH_LIMIT` lines. The parser, the local link line and
the renderer all find it with :func:`find_frontmatter_close`, so they always
agree on where the block ends.
"""

from __future__ import annotations

from .constants import FRONTMATTER_DELIMITER

#: The closing ``---`` must come within this many lines of the opening one.
#: The front matter holds a handful of short fields; the bound avoids scanning
#: a large file that has no closing ``---``.
FRONTMATTER_SEARCH_LIMIT = 50


def find_frontmatter_close(lines: list[str]) -> int | None:
    """
    Index of the closing ``---`` in ``lines`` (as from ``splitlines``, with or
    without line endings), or ``None`` when the first line is not ``---`` or
    no closing line comes within :data:`FRONTMATTER_SEARCH_LIMIT` lines.
    """
    if not lines or lines[0].rstrip() != FRONTMATTER_DELIMITER:
        return None
    for i in range(1, min(len(lines), FRONTMATTER_SEARCH_LIMIT + 1)):
        if lines[i].rstrip() == FRONTMATTER_DELIMITER:
            return i
    return None


def strip_frontmatter(content: str) -> str:
    """
    ``content`` without its front matter block and the whitespace after it;
    unchanged when it has none.
    """
    lines = content.splitlines(keepends=True)
    close = find_frontmatter_close(lines)
    if close is None:
        return content
    return "".join(lines[close + 1 :]).lstrip()

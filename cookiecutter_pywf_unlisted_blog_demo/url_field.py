# -*- coding: utf-8 -*-

"""
Keep the ``url`` line of a README's front matter in step with its ``blog_id``.

``url`` is the page's own public link, ``https://<domain>/<prefix>/<blog_id>/index.html``.
It is a copy for people: opened in an editor, Quick Look or a file search, the
README shows where its page lives. Nothing reads it back: the build always
derives the link from ``blog_id`` and the config.

Only :func:`sync_url_field` writes it, and the build calls it on every page
before rendering, so the copy cannot drift: a changed domain or prefix is
picked up by the next build. Never write the line by hand.

The edit is text level, not a parse-and-emit round trip: only the ``url`` line
changes, everything else in the file stays byte for byte.

The line always sits right below ``blog_id``::

    ---
    blog_id: Hq7RtYp3MxVb9KcW
    url: https://blogs.example.com/blogs/Hq7RtYp3MxVb9KcW/index.html
    description: "..."
    ---
"""

from __future__ import annotations

import typing as T

from pathlib import Path

import yaml

from .constants import FRONTMATTER_DELIMITER
from .constants import MetadataKeyEnum
from .utils import build_blog_url
from .utils import is_valid_blog_id

#: Same bound as the parser: the closing ``---`` must come within this many lines.
_FRONTMATTER_SEARCH_LIMIT = 50

_BLOG_ID_PREFIX = f"{MetadataKeyEnum.blog_id.value}:"
_URL_PREFIX = f"{MetadataKeyEnum.url.value}:"


def _frontmatter_close_index(lines: list[str]) -> int | None:
    """Index of the closing ``---`` line, or ``None`` without a front matter block."""
    if not lines or lines[0].rstrip() != FRONTMATTER_DELIMITER:
        return None
    limit = min(len(lines), _FRONTMATTER_SEARCH_LIMIT + 1)
    for i in range(1, limit):
        if lines[i].rstrip() == FRONTMATTER_DELIMITER:
            return i
    return None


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


def set_url_line(text: str, url: str) -> str:
    """
    Return ``text`` with exactly one ``url: <url>`` line, right below the
    ``blog_id:`` line of the front matter. Any other ``url:`` line in the front
    matter is removed. The rest of the file is unchanged.

    ``text`` is returned as is when it has no front matter or no ``blog_id:``
    line: there is nothing to anchor the line to.
    """
    lines = text.splitlines(keepends=True)
    close = _frontmatter_close_index(lines)
    if close is None:
        return text
    head = lines[1:close]
    if not any(line.startswith(_BLOG_ID_PREFIX) for line in head):
        return text
    # Every head line ends with a newline: the closing ``---`` follows it.
    new_head: list[str] = []
    for line in head:
        if line.startswith(_URL_PREFIX):
            continue
        new_head.append(line)
        if line.startswith(_BLOG_ID_PREFIX):
            new_head.append(f"{_URL_PREFIX} {url}\n")
    return "".join(lines[:1] + new_head + lines[close:])


def sync_url_field(
    md_path: Path,
    domain: str,
    prefix: str,
    real_run: bool = True,
) -> bool:
    """
    Insert or refresh the ``url`` line of one README, right below its
    ``blog_id``.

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
    new_text = set_url_line(text, url)
    if new_text == text:
        return False
    if real_run:
        md_path.write_text(new_text, encoding="utf-8")
    return True

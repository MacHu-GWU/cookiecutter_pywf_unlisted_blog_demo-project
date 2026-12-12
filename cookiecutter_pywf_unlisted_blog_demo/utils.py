# -*- coding: utf-8 -*-

"""
Pure helper functions: random ``blog_id`` generation, charset/length validation,
and public URL building.

**This module is deliberately simple**: pure computation only (no I/O, no parsing),
no file reads or writes, no knowledge of document structure. Those belong in
:mod:`.parser` / :mod:`.renderer` (document parse/render) and :mod:`.builder` (build
decisions and pipeline). This layering lets higher-level modules compose these
helpers safely and keeps the unit tests light.
"""

from __future__ import annotations

import typing as T
import secrets

from pathlib import Path

from .constants import BLOG_ID_CHARSET
from .constants import BLOG_ID_LENGTH
from .constants import COPYABLE_SOURCE_EXTS
from .constants import PUBLIC_HTML_SUFFIX
from .constants import RAW_MD_FILENAME


_BLOG_ID_CHARSET_SET = frozenset(BLOG_ID_CHARSET)


def new_blog_id(
    length: int = BLOG_ID_LENGTH,
    charset: str = BLOG_ID_CHARSET,
) -> str:
    """
    Generate a random blog_id.

    By default 16 characters drawn from a 57-character charset, about 93.3 bits of
    entropy.
    """
    return "".join(secrets.choice(charset) for _ in range(length))


def is_valid_blog_id(
    blog_id: T.Any,
    length: int = BLOG_ID_LENGTH,
) -> bool:
    """Check ``blog_id``: right length, and every character is in the charset."""
    if not isinstance(blog_id, str):
        return False
    if len(blog_id) != length:
        return False
    return all(ch in _BLOG_ID_CHARSET_SET for ch in blog_id)


def build_blog_url(
    blog_id: str,
    domain: str,
    prefix: str,
    with_index_html: bool = True,
) -> str:
    """
    Build the public URL of a blog from ``blog_id``, ``domain`` and ``prefix``.

    :param with_index_html: If True (the default), the URL ends with
        ``.../<blog_id>/index.html``; if False, it ends with ``.../<blog_id>/``.
    """
    domain = domain.strip("/")
    prefix = prefix.strip("/")
    tail = "index.html" if with_index_html else ""
    return f"https://{domain}/{prefix}/{blog_id}/{tail}"


def build_blog_md_url(
    blog_id: str,
    domain: str,
    prefix: str,
) -> str:
    """
    Build the public URL of a page's raw markdown, ``.../<blog_id>/index.md``:
    a verbatim copy of its ``README.md``, for AI readers.
    """
    domain = domain.strip("/")
    prefix = prefix.strip("/")
    return f"https://{domain}/{prefix}/{blog_id}/{RAW_MD_FILENAME}"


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

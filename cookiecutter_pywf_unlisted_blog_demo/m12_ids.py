# -*- coding: utf-8 -*-

"""
Random ids: ``blog_id`` and the search page slug (generate, validate, hash, mask).

Layer: L1 primitives. I/O: none (pure).
"""

from __future__ import annotations

import typing as T

import hashlib
import secrets
from pathlib import Path

from .constants import BLOG_ID_CHARSET
from .constants import BLOG_ID_LENGTH
from .constants import SEARCH_SLUG_LENGTH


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


def is_valid_search_slug(slug: str) -> bool:
    """Exactly :data:`SEARCH_SLUG_LENGTH` characters of the ``blog_id`` charset."""
    return is_valid_blog_id(slug, length=SEARCH_SLUG_LENGTH)


#: The error for an invalid ``ULBLOG_SEARCH_SLUG``. It never shows the slug.
INVALID_SEARCH_SLUG_MESSAGE = (
    f"ULBLOG_SEARCH_SLUG must be {SEARCH_SLUG_LENGTH} characters of the "
    f"blog_id charset; generate one with `ulblog new-search-slug`."
)


def find_duplicates(pairs: T.Iterable[tuple[str, Path]]) -> dict[str, list[Path]]:
    """
    The ids that appear more than once in ``(id, path)`` pairs, each with its
    paths in input order; ``{}`` when every id is unique.
    """
    by_id: dict[str, list[Path]] = {}
    for blog_id, path in pairs:
        by_id.setdefault(blog_id, []).append(path)
    return {bid: paths for bid, paths in by_id.items() if len(paths) > 1}

    # fmt: on


def hash_search_slug(search_slug: str) -> str:
    """SHA-256 hex of the slug, or ``""`` for no search page."""
    if not search_slug:
        return ""
    return hashlib.sha256(search_slug.encode("utf-8")).hexdigest()


def mask_search_slug(text: str, search_slug: str) -> str:
    """Replace the search page slug in a key, URL or log line with ``<search-page>``."""
    if not search_slug:
        return text
    return text.replace(search_slug, "<search-page>")

# -*- coding: utf-8 -*-

"""
File naming rules of the content tree and the build output, and file hashing.

Layer: L1 primitives. I/O: reads a file to hash it.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .constants import COPYABLE_SOURCE_EXTS
from .constants import PUBLIC_HTML_SUFFIX


def is_copyable_asset(path: Path) -> bool:
    """
    Decide whether a file in a blog source directory is copied to the output
    directory.

    Two independent channels:

    1. The extension is in :data:`~.constants.COPYABLE_SOURCE_EXTS` (images and ``.py``
       attachments), case-insensitive.
    2. A hand-written HTML side page whose file name ends with
       :data:`PUBLIC_HTML_SUFFIX`.

    Nothing else is copied. In particular, an ``.html`` without that suffix is
    kept out — it is usually a local preview or a saved web page, not something
    the author means to publish.
    """
    if path.suffix.lower() == ".html":
        return path.name.lower().endswith(PUBLIC_HTML_SUFFIX)
    return path.suffix.lower() in COPYABLE_SOURCE_EXTS


# Valid folder name: A-Z a-z 0-9 and dash; no other special characters.
_VALID_FOLDER_NAME_RE = re.compile(r"^[A-Za-z0-9-]+$")

# Blog folder name: must start with a digit; otherwise same as above.
_VALID_BLOG_FOLDER_NAME_RE = re.compile(r"^[0-9][A-Za-z0-9-]*$")


# ============================================================================
# Internal helpers
# ============================================================================
def is_valid_group_folder_name(name: str) -> bool:
    """Not hidden, and the folder name matches ``[A-Za-z0-9-]+``."""
    return (name.startswith(".") is False) and (
        _VALID_FOLDER_NAME_RE.match(name) is not None
    )


def is_valid_blog_folder_name(name: str) -> bool:
    """Valid blog folder name: starts with a digit, the rest is ``[A-Za-z0-9-]``."""
    return _VALID_BLOG_FOLDER_NAME_RE.match(name) is not None

    # fmt: on


def md5_of_bytes(data: bytes) -> str:
    """MD5 hex of ``data``: what R2 returns as the ETag of a single-part upload."""
    return hashlib.md5(data).hexdigest()


def hash_file(path: Path) -> tuple[str, int]:
    """``(md5 hex, size)`` of one file."""
    data = path.read_bytes()
    return md5_of_bytes(data), len(data)

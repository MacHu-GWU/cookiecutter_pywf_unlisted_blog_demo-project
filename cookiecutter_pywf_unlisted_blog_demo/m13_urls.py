# -*- coding: utf-8 -*-

"""
Public URLs: a page, its raw markdown, an R2 key, a source file on GitHub.

Layer: L1 primitives. I/O: none (pure).
"""

from __future__ import annotations

from .constants import RAW_MD_FILENAME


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

    # fmt: on


def github_source_url(github_repo_url: str, source_path: str) -> str:
    """
    ``<github_repo_url>/blob/HEAD/<source_path>``: the file on the repo's
    default branch; ``""`` when no repo URL is configured.
    """
    if not github_repo_url:
        return ""
    return f"{github_repo_url.rstrip('/')}/blob/HEAD/{source_path}"


def key_to_url(domain: str, key: str) -> str:
    """Turn an R2 bucket key into its public URL (for logs and reports)."""
    return f"https://{domain.strip('/')}/{key.lstrip('/')}"

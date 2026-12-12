# -*- coding: utf-8 -*-

"""
Write the local link line into a source README.

Layer: L6 local write pipeline. I/O: reads and writes blogs/.
"""

from __future__ import annotations

from pathlib import Path

from .m13_urls import build_blog_url
from .m22_local_link import read_blog_id
from .m22_local_link import set_local_link


def sync_local_link(
    md_path: Path,
    domain: str,
    prefix: str,
    real_run: bool = True,
) -> bool:
    """
    Insert or refresh the local link line of one README, right below its H1.

    The URL is built from the file's own ``blog_id`` with
    :func:`~.m13_urls.build_blog_url`. A file without a VALID ``blog_id`` is left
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

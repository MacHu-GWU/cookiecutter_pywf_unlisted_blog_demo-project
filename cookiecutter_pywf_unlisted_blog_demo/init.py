# -*- coding: utf-8 -*-

"""
Initialize the README.md of a Group / SubGroup / Blog directory.

All parameters of the three public functions are required; this module does no
environment variable lookup or path resolution. The CLI layer handles env var
fallbacks and path normalization before calling it.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .emitter import emit_blog
from .emitter import emit_group
from .emitter import emit_subgroup
from .models import BlogDoc
from .models import BlogMetadata
from .models import BlogProperty
from .models import DocField
from .models import FieldStatusEnum
from .models import GroupDoc
from .models import GroupProperty
from .models import Link
from .models import SubGroupDoc
from .models import SubGroupMetadata
from .models import SubGroupProperty
from .utils import build_blog_url
from .utils import new_blog_id


def _valid_field(value):
    """Shortcut to build a VALID DocField."""
    return DocField(status=FieldStatusEnum.VALID, raw=str(value), value=value)


def _valid_link_field(url: str) -> DocField[Link]:
    link = Link(title=url, url=url)
    return DocField(
        status=FieldStatusEnum.VALID,
        raw=f"[{url}]({url})",
        value=link,
    )


def init_group(dir_path: Path, h1: str) -> Path:
    """
    Create a Group README.md under ``dir_path``.

    :param dir_path: target directory (created if missing).
    :param h1: H1 title.
    :returns: path of the README.md written.
    :raises FileExistsError: if README.md already exists.
    """
    readme = dir_path / "README.md"
    if readme.exists():
        raise FileExistsError(f"README.md already exists: {readme}")
    doc = GroupDoc(
        prop=GroupProperty(h1=_valid_field(h1)),
    )
    content = emit_group(doc)
    dir_path.mkdir(parents=True, exist_ok=True)
    readme.write_text(content, encoding="utf-8")
    return readme


def init_subgroup(
    dir_path: Path,
    h1: str,
    domain: str,
    prefix: str,
) -> Path:
    """
    Create a SubGroup README.md under ``dir_path``.

    Generates a ``blog_id``, builds the ``本文链接``, and sets ``更新时间`` to today.

    :param dir_path: target directory (created if missing).
    :param h1: H1 title.
    :param domain: public R2 domain.
    :param prefix: R2 prefix.
    :returns: path of the README.md written.
    :raises FileExistsError: if README.md already exists.
    """
    readme = dir_path / "README.md"
    if readme.exists():
        raise FileExistsError(f"README.md already exists: {readme}")
    blog_id = new_blog_id()
    link_url = build_blog_url(blog_id=blog_id, domain=domain, prefix=prefix)
    doc = SubGroupDoc(
        metadata=SubGroupMetadata(blog_id=_valid_field(blog_id)),
        prop=SubGroupProperty(
            h1=_valid_field(h1),
            update_at=_valid_field(date.today()),
            link=_valid_link_field(link_url),
            toc=DocField(status=FieldStatusEnum.VALID, raw="", value=[]),
        ),
    )
    content = emit_subgroup(doc)
    dir_path.mkdir(parents=True, exist_ok=True)
    readme.write_text(content, encoding="utf-8")
    return readme


def init_blog(
    dir_path: Path,
    h1: str,
    domain: str,
    prefix: str,
    author: str,
) -> Path:
    """
    Create a Blog README.md under ``dir_path``.

    Generates a ``blog_id``, builds the ``本文链接``, and sets ``更新时间`` to today.

    :param dir_path: target directory (created if missing).
    :param h1: H1 title.
    :param domain: public R2 domain.
    :param prefix: R2 prefix.
    :param author: author name.
    :returns: path of the README.md written.
    :raises FileExistsError: if README.md already exists.
    """
    readme = dir_path / "README.md"
    if readme.exists():
        raise FileExistsError(f"README.md already exists: {readme}")
    blog_id = new_blog_id()
    link_url = build_blog_url(blog_id=blog_id, domain=domain, prefix=prefix)
    doc = BlogDoc(
        metadata=BlogMetadata(blog_id=_valid_field(blog_id)),
        prop=BlogProperty(
            h1=_valid_field(h1),
            author=_valid_field(author),
            update_at=_valid_field(date.today()),
            link=_valid_link_field(link_url),
        ),
    )
    content = emit_blog(doc)
    dir_path.mkdir(parents=True, exist_ok=True)
    readme.write_text(content, encoding="utf-8")
    return readme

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
from .models import SubGroupDoc
from .models import SubGroupMetadata
from .models import SubGroupProperty
from .utils import new_blog_id


def _valid_field(value):
    """Shortcut to build a VALID DocField."""
    return DocField(status=FieldStatusEnum.VALID, raw=str(value), value=value)


def _placeholder_field(raw: str) -> DocField[str]:
    """An empty field the author must fill in; ``check`` reports it until then."""
    return DocField(status=FieldStatusEnum.INVALID, raw=raw, error="to be written")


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
    description: str = "",
) -> Path:
    """
    Create a SubGroup README.md under ``dir_path``.

    Generates a ``blog_id``, and sets ``created_at`` and ``updated_at`` to
    today. An empty ``description`` is written as ``""`` for the author to fill
    in; ``check`` reports it until then.

    :param dir_path: target directory (created if missing).
    :param h1: H1 title.
    :param description: one or two sentences on what the series covers.
    :returns: path of the README.md written.
    :raises FileExistsError: if README.md already exists.
    """
    readme = dir_path / "README.md"
    if readme.exists():
        raise FileExistsError(f"README.md already exists: {readme}")
    today = date.today()
    doc = SubGroupDoc(
        metadata=SubGroupMetadata(
            blog_id=_valid_field(new_blog_id()),
            description=_valid_field(description)
            if description
            else _placeholder_field(""),
            created_at=_valid_field(today),
            updated_at=_valid_field(today),
        ),
        prop=SubGroupProperty(
            h1=_valid_field(h1),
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
    author: str,
    description: str = "",
) -> Path:
    """
    Create a Blog README.md under ``dir_path``.

    Generates a ``blog_id``, and sets ``created_at`` and ``updated_at`` to
    today. An empty ``description`` is written as ``""`` for the author to fill
    in; ``check`` reports it until then.

    :param dir_path: target directory (created if missing).
    :param h1: H1 title.
    :param author: author name.
    :param description: one or two sentences on what the post covers.
    :returns: path of the README.md written.
    :raises FileExistsError: if README.md already exists.
    """
    readme = dir_path / "README.md"
    if readme.exists():
        raise FileExistsError(f"README.md already exists: {readme}")
    today = date.today()
    doc = BlogDoc(
        metadata=BlogMetadata(
            blog_id=_valid_field(new_blog_id()),
            description=_valid_field(description)
            if description
            else _placeholder_field(""),
            author=_valid_field(author),
            created_at=_valid_field(today),
            updated_at=_valid_field(today),
        ),
        prop=BlogProperty(h1=_valid_field(h1)),
    )
    content = emit_blog(doc)
    dir_path.mkdir(parents=True, exist_ok=True)
    readme.write_text(content, encoding="utf-8")
    return readme

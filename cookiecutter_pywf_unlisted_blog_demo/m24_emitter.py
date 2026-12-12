# -*- coding: utf-8 -*-

"""
Emitter for blog documents (models to markdown text).

Layer: L2 document text. I/O: none (pure; reads the bundled templates).

Blog document emitter — the inverse of the parser.

Three public functions, :func:`emit_group`, :func:`emit_subgroup` and
:func:`emit_blog`, take the matching Doc model and return a markdown string (the
full file, for write-back).

The template context is always passed as a frozen dataclass and accessed in the
template as ``data.<field>``.
"""

from __future__ import annotations

import dataclasses
import json

from jinja2 import Environment
from jinja2 import PackageLoader

from .constants import FRONTMATTER_DELIMITER
from .constants import INDEX_PAGE_TOC_HEADING
from .constants import MetadataKeyEnum
from .m11_models import BaseMetadata
from .m11_models import BlogDoc
from .m11_models import DocField
from .m11_models import GroupDoc
from .m11_models import Link
from .m11_models import SubGroupDoc


_env = Environment(
    loader=PackageLoader(__package__, "templates"),
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)

_GROUP_TEMPLATE = _env.get_template("group.jinja")

_SUBGROUP_TEMPLATE = _env.get_template("subgroup.jinja")

_BLOG_TEMPLATE = _env.get_template("blog.jinja")

# ============================================================================
# Render data — template context dataclasses
# ============================================================================
# Why frozen dataclasses: once built, a template context must not change.
# frozen=True blocks accidental assignment and makes it obvious in review that
# the data is final before the template renders.
# ============================================================================


@dataclasses.dataclass(frozen=True)
class GroupRenderData:
    """Template context for a Group."""

    # fmt: off
    h1: str  #: The H1 title.
    body: str  #: The body, stripped.

    # fmt: on


@dataclasses.dataclass(frozen=True)
class SubGroupRenderData:
    """Template context for a SubGroup."""

    # fmt: off
    frontmatter: str  #: The whole front matter block, delimiters included.
    toc_heading: str  #: Text of the 文章目录 H2.
    h1: str  #: The H1 title.
    body: str  #: The body before the TOC, stripped.
    toc: list[Link] | None  #: ``None``: no TOC section; ``[]``: heading with no entries.

    # fmt: on


@dataclasses.dataclass(frozen=True)
class BlogRenderData:
    """Template context for a Blog."""

    # fmt: off
    frontmatter: str  #: The whole front matter block, delimiters included.
    h1: str  #: The H1 title.
    body: str  #: The body, stripped.

    # fmt: on


# ============================================================================
# Internal: building the front matter
# ============================================================================


def _quote(text: str) -> str:
    """A YAML double-quoted scalar. JSON string syntax is valid YAML."""
    return json.dumps(text, ensure_ascii=False)


def _format_field(key: MetadataKeyEnum, field: DocField) -> str | None:
    """
    One front matter line, or ``None`` to leave the key out.

    - VALID: the canonical form. ``blog_id`` is a bare value; text and dates
      are double-quoted.
    - INVALID: the original text, quoted, so a write-back never destroys what
      the author typed.
    - MISSING: left out, except ``blog_id``, which is always written (empty
      for a new document) so ``repair-blog-ids`` has a place to fill.
    - ``draft``: written as ``draft: true`` only when VALID ``True``; the
      default ``False`` is left out.
    """
    if key is MetadataKeyEnum.draft and field.is_valid:
        return f"{key.value}: true" if field.value is True else None
    if field.is_valid:
        value = field.value
        if key is MetadataKeyEnum.blog_id:
            return f"{key.value}: {value}"
        if hasattr(value, "isoformat"):
            return f"{key.value}: {_quote(value.isoformat())}"
        return f"{key.value}: {_quote(value)}"
    if field.is_invalid and field.raw is not None:
        return f"{key.value}: {_quote(field.raw)}"
    if key is MetadataKeyEnum.blog_id:
        return f"{key.value}:"
    return None


def _build_frontmatter(metadata: BaseMetadata) -> str:
    """The front matter block in :class:`~.constants.MetadataKeyEnum` order."""
    lines = [FRONTMATTER_DELIMITER]
    for key in MetadataKeyEnum:
        field = getattr(metadata, key.value, None)
        if field is None:  # ``author`` on a subgroup
            continue
        line = _format_field(key, field)
        if line is not None:
            lines.append(line)
    lines.append(FRONTMATTER_DELIMITER)
    return "\n".join(lines)


def _finish(text: str) -> str:
    if not text.endswith("\n"):
        text += "\n"
    return text


# ============================================================================
# Public API
# ============================================================================


def emit_group(doc: GroupDoc) -> str:
    """Emit a GroupDoc as a markdown string.

    A Group has no metadata, only an H1 and a body.
    """
    data = GroupRenderData(
        h1=doc.prop.h1.value or "",
        body=(doc.prop.body.value or "").strip(),
    )
    return _finish(_GROUP_TEMPLATE.render(data=data))


def emit_subgroup(doc: SubGroupDoc) -> str:
    """Emit a SubGroupDoc as a markdown string: front matter, H1, body, and TOC."""
    # toc: None means no TOC section is rendered; [] renders the heading with no entries
    toc: list[Link] | None = None
    if doc.prop.toc.is_valid:
        toc = doc.prop.toc.value

    data = SubGroupRenderData(
        frontmatter=_build_frontmatter(doc.metadata),
        toc_heading=INDEX_PAGE_TOC_HEADING,
        h1=doc.prop.h1.value or "",
        body=(doc.prop.body.value or "").strip(),
        toc=toc,
    )
    return _finish(_SUBGROUP_TEMPLATE.render(data=data))


def emit_blog(doc: BlogDoc) -> str:
    """Emit a BlogDoc as a markdown string: front matter, H1, and body."""
    data = BlogRenderData(
        frontmatter=_build_frontmatter(doc.metadata),
        h1=doc.prop.h1.value or "",
        body=(doc.prop.body.value or "").strip(),
    )
    return _finish(_BLOG_TEMPLATE.render(data=data))

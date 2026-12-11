# -*- coding: utf-8 -*-

"""
Blog document emitter — the inverse of the parser.

Three public functions, :func:`emit_group`, :func:`emit_subgroup` and
:func:`emit_blog`, take the matching Doc model and return a markdown string (the
full file, for write-back).

The template context is always passed as a frozen dataclass and accessed in the
template as ``data.<field>``.
"""

from __future__ import annotations

import dataclasses

from jinja2 import Environment
from jinja2 import PackageLoader

from .constants import FRONTMATTER_DELIMITER
from .constants import INDEX_PAGE_TOC_HEADING
from .constants import LINK_FORMAT
from .constants import MetadataKeyEnum
from .constants import PropertyKeyEnum
from .constants import QUOTE_FIELD_FORMAT
from .models import BlogDoc
from .models import BlogProperty
from .models import GroupDoc
from .models import Link
from .models import SubGroupDoc
from .models import SubGroupProperty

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
    h1: str
    body: str
    # fmt: on


@dataclasses.dataclass(frozen=True)
class SubGroupRenderData:
    """Template context for a SubGroup."""

    # fmt: off
    frontmatter_delimiter: str
    metadata_key_blog_id: str
    toc_heading: str
    blog_id: str
    h1: str
    quote_block: str
    body: str
    toc: list[Link] | None
    # fmt: on


@dataclasses.dataclass(frozen=True)
class BlogRenderData:
    """Template context for a Blog."""

    # fmt: off
    frontmatter_delimiter: str
    metadata_key_blog_id: str
    blog_id: str
    h1: str
    quote_block: str
    body: str
    # fmt: on


# ============================================================================
# Internal: building the quote block
# ============================================================================


def _format_link(link: Link) -> str:
    """Format a Markdown link: ``[title](url)``."""
    return LINK_FORMAT.format(title=link.title, url=link.url)


def _format_quote_line(key: PropertyKeyEnum, value: str) -> str:
    """Format a blockquote property line: ``> - **key**: value``."""
    return QUOTE_FIELD_FORMAT.format(key=key.value, value=value)


def _build_quote_block(prop: SubGroupProperty | BlogProperty) -> str:
    """Build the blockquote text from a SubGroupProperty or BlogProperty (VALID fields only).

    Field order: 主题 → 作者 (Blog only) → 更新时间 → 本文链接.
    """
    lines: list[str] = []
    if prop.topic.is_valid:
        lines.append(_format_quote_line(PropertyKeyEnum.topic, prop.topic.value))
    author = getattr(prop, "author", None)
    if author is not None and author.is_valid:
        lines.append(_format_quote_line(PropertyKeyEnum.author, author.value))
    if prop.update_at.is_valid:
        lines.append(
            _format_quote_line(
                PropertyKeyEnum.update_at, prop.update_at.value.isoformat()
            )
        )
    if prop.link.is_valid:
        lines.append(
            _format_quote_line(PropertyKeyEnum.link, _format_link(prop.link.value))
        )
    return "\n".join(lines)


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
    result = _GROUP_TEMPLATE.render(data=data)
    if not result.endswith("\n"):
        result += "\n"
    return result


def emit_subgroup(doc: SubGroupDoc) -> str:
    """Emit a SubGroupDoc as a markdown string.

    Includes the frontmatter, H1, blockquote, body, and TOC.
    """
    # toc: None means no TOC section is rendered; [] renders the heading with no entries
    toc: list[Link] | None = None
    if doc.prop.toc.is_valid:
        toc = doc.prop.toc.value

    data = SubGroupRenderData(
        frontmatter_delimiter=FRONTMATTER_DELIMITER,
        metadata_key_blog_id=MetadataKeyEnum.blog_id.value,
        toc_heading=INDEX_PAGE_TOC_HEADING,
        blog_id=doc.metadata.blog_id.value or "",
        h1=doc.prop.h1.value or "",
        quote_block=_build_quote_block(doc.prop),
        body=(doc.prop.body.value or "").strip(),
        toc=toc,
    )
    result = _SUBGROUP_TEMPLATE.render(data=data)
    if not result.endswith("\n"):
        result += "\n"
    return result


def emit_blog(doc: BlogDoc) -> str:
    """Emit a BlogDoc as a markdown string.

    Includes the frontmatter, H1, blockquote, and body.
    """
    data = BlogRenderData(
        frontmatter_delimiter=FRONTMATTER_DELIMITER,
        metadata_key_blog_id=MetadataKeyEnum.blog_id.value,
        blog_id=doc.metadata.blog_id.value or "",
        h1=doc.prop.h1.value or "",
        quote_block=_build_quote_block(doc.prop),
        body=(doc.prop.body.value or "").strip(),
    )
    result = _BLOG_TEMPLATE.render(data=data)
    if not result.endswith("\n"):
        result += "\n"
    return result

# -*- coding: utf-8 -*-

"""
博客文档 emitter — parser 的逆操作.

三个公开函数: :func:`emit_group`, :func:`emit_subgroup`, :func:`emit_blog`,
输入对应的 Doc 模型, 输出 markdown 字符串 (全文回写).

模板上下文统一通过 frozen dataclass 传入, 模板中以 ``data.<field>`` 访问.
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
# Render data — 模板上下文 dataclass
# ============================================================================
# 为什么用 frozen dataclass: 模板上下文一旦构建就不应被修改. frozen=True
# 阻止意外赋值, 也让代码审查时一眼看出数据在模板渲染前已定型.
# ============================================================================


@dataclasses.dataclass(frozen=True)
class GroupRenderData:
    """Group 模板上下文."""

    # fmt: off
    h1: str
    body: str
    # fmt: on


@dataclasses.dataclass(frozen=True)
class SubGroupRenderData:
    """SubGroup 模板上下文."""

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
    """Blog 模板上下文."""

    # fmt: off
    frontmatter_delimiter: str
    metadata_key_blog_id: str
    blog_id: str
    h1: str
    quote_block: str
    body: str
    # fmt: on


# ============================================================================
# 内部: quote block 构建
# ============================================================================


def _format_link(link: Link) -> str:
    """格式化 Markdown 链接: ``[title](url)``."""
    return LINK_FORMAT.format(title=link.title, url=link.url)


def _format_quote_line(key: PropertyKeyEnum, value: str) -> str:
    """格式化 blockquote 属性行: ``> - **key**: value``."""
    return QUOTE_FIELD_FORMAT.format(key=key.value, value=value)


def _build_quote_block(prop: SubGroupProperty | BlogProperty) -> str:
    """从 SubGroupProperty 或 BlogProperty 构建 blockquote 文本 (仅 VALID 字段).

    字段顺序: 主题 → 作者 (仅 Blog) → 更新时间 → 本文链接.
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
# 公开 API
# ============================================================================


def emit_group(doc: GroupDoc) -> str:
    """将 GroupDoc 输出为 markdown 字符串.

    Group 无 metadata, 仅 H1 + body.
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
    """将 SubGroupDoc 输出为 markdown 字符串.

    包含 frontmatter, H1, blockquote, body, TOC.
    """
    # toc: None 表示不渲染 TOC section, [] 表示渲染标题但无条目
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
    """将 BlogDoc 输出为 markdown 字符串.

    包含 frontmatter, H1, blockquote, body.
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

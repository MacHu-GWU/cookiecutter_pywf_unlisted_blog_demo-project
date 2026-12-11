# -*- coding: utf-8 -*-

"""
博客文档的 Pydantic 数据模型.

三层结构:
- Group:    ``blogs/<group>/README.md`` — 纯组织用途, 不参与构建.
- SubGroup: ``blogs/<group>/<sub-group>/README.md`` — 博客系列索引, 参与构建.
- Blog:     ``blogs/<group>/<sub-group>/<blog-seq>-<blog-slug>/README.md`` — 单篇博客.

每个字段都是 ``DocField`` 对象, 携带三态 (MISSING / INVALID / VALID),
使得 parser 永远成功, 永远返回结果, 由上层决定如何处理.

**为什么用三态而非 ``Optional + ValidationError``:**

博客 README.md 是人手写的, "坏" 的方式多种多样 (缺字段 / 格式错 / 链接过期).
如果 parser 一遇到坏数据就抛异常, 扫描 100 篇博客只要第 1 篇坏了就全部中断,
导致 repair / build / list 这类批量操作无法继续. 三态设计让 parser 把"坏在哪"
作为数据带回来, 由上层决定: repair 去修它, build 跳过它, list 展示它.
"""

from __future__ import annotations

import typing as T
import enum
from datetime import date

from pydantic import BaseModel

ValueType = T.TypeVar("ValueType")


# ============================================================================
# Field — 三态 parse 结果
# ============================================================================


class FieldStatusEnum(str, enum.Enum):
    """三态: 文件里没这字段 / 有但值无效 / 有且值有效."""

    MISSING = "missing"
    INVALID = "invalid"
    VALID = "valid"


class DocField(BaseModel, T.Generic[ValueType]):
    """
    单个字段的 parse 结果.

    - ``status``: 三态之一.
    - ``raw``: 原始文本 (原样保留, 用于 debug / 报错).
    - ``value``: parse 后的值, 仅 VALID 时有意义.
    - ``error``: INVALID 时的人话错误描述.
    """

    # fmt: off
    status: FieldStatusEnum = FieldStatusEnum.MISSING
    raw: str | None = None
    value: ValueType | None = None
    error: str | None = None
    # fmt: on

    @property
    def is_valid(self) -> bool:
        return self.status == FieldStatusEnum.VALID

    @property
    def is_missing(self) -> bool:
        return self.status == FieldStatusEnum.MISSING

    @property
    def is_invalid(self) -> bool:
        return self.status == FieldStatusEnum.INVALID


# ============================================================================
# 基础值对象
# ============================================================================


class Link(BaseModel):
    """Markdown 链接: ``[title](url)``."""

    # fmt: off
    title: str
    url: str
    # fmt: on


# ============================================================================
# Metadata — YAML frontmatter (只有 SubGroup 和 Blog 才有)
# ============================================================================


class BaseMetadata(BaseModel):
    """SubGroup / Blog 共有的 YAML frontmatter 字段."""

    # fmt: off
    blog_id: DocField[str] = DocField()
    # fmt: on


class SubGroupMetadata(BaseMetadata):
    """SubGroup 层级的 YAML frontmatter."""

    pass


class BlogMetadata(BaseMetadata):
    """Blog 层级的 YAML frontmatter."""

    pass


# ============================================================================
# Property — markdown 可见内容
# ============================================================================


class BaseProperty(BaseModel):
    """SubGroup / Blog 共有的属性."""

    # fmt: off
    h1: DocField[str] = DocField()
    topic: DocField[str] = DocField()
    update_at: DocField[date] = DocField()
    link: DocField[Link] = DocField()
    body: DocField[str] = DocField()
    # fmt: on


class GroupProperty(BaseModel):
    """Group 层级属性: 纯组织用途, 只有标题和正文."""

    # fmt: off
    h1: DocField[str] = DocField()
    body: DocField[str] = DocField()
    # fmt: on


class SubGroupProperty(BaseProperty):
    """SubGroup 层级属性, 含文章目录."""

    # fmt: off
    toc: DocField[list[Link]] = DocField()
    # fmt: on


class BlogProperty(BaseProperty):
    """Blog 层级属性, 多一个 author 字段."""

    # fmt: off
    author: DocField[str] = DocField()
    # fmt: on


# ============================================================================
# Doc — parse 结果
# ============================================================================


class GroupDoc(BaseModel):
    """Group 层级的 parse 结果. 无 metadata, 不参与构建."""

    # fmt: off
    prop: GroupProperty = GroupProperty()
    # fmt: on


class SubGroupDoc(BaseModel):
    """SubGroup 层级的 parse 结果."""

    # fmt: off
    metadata: SubGroupMetadata = SubGroupMetadata()
    prop: SubGroupProperty = SubGroupProperty()
    # fmt: on


class BlogDoc(BaseModel):
    """Blog 层级的 parse 结果."""

    # fmt: off
    metadata: BlogMetadata = BlogMetadata()
    prop: BlogProperty = BlogProperty()
    # fmt: on

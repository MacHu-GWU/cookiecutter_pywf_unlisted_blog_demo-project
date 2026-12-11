# -*- coding: utf-8 -*-

"""
Pydantic data models for blog documents.

Three levels:
- Group:    ``blogs/<group>/README.md`` — organizational only, not built.
- SubGroup: ``blogs/<group>/<sub-group>/README.md`` — index of a blog series, built.
- Blog:     ``blogs/<group>/<sub-group>/<blog-seq>-<blog-slug>/README.md`` — a single post.

Every field is a ``DocField`` carrying one of three states (MISSING / INVALID /
VALID), so the parser always succeeds and always returns a result; the caller
decides what to do with it.

**Why three states instead of ``Optional + ValidationError``:**

Blog README.md files are written by hand and can be broken in many ways (missing
fields, bad formatting, stale links). If the parser raised on the first bad value,
scanning 100 posts would abort as soon as the first one was broken, and batch
operations such as repair / build / list could not continue. With three states the
parser returns "what is broken" as data, and the caller decides: repair fixes it,
build skips it, list shows it.
"""

from __future__ import annotations

import typing as T
import enum
from datetime import date

from pydantic import BaseModel

ValueType = T.TypeVar("ValueType")


# ============================================================================
# Field — three-state parse result
# ============================================================================


class FieldStatusEnum(str, enum.Enum):
    """Three states: field absent from the file / present but invalid / present and valid."""

    MISSING = "missing"
    INVALID = "invalid"
    VALID = "valid"


class DocField(BaseModel, T.Generic[ValueType]):
    """
    Parse result of a single field.

    - ``status``: one of the three states.
    - ``raw``: the original text, kept verbatim for debugging and error messages.
    - ``value``: the parsed value, meaningful only when VALID.
    - ``error``: a human-readable error description when INVALID.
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
# Basic value objects
# ============================================================================


class Link(BaseModel):
    """Markdown link: ``[title](url)``."""

    # fmt: off
    title: str
    url: str
    # fmt: on


# ============================================================================
# Metadata — YAML frontmatter (only SubGroup and Blog have it)
# ============================================================================


class BaseMetadata(BaseModel):
    """YAML frontmatter fields shared by SubGroup and Blog."""

    # fmt: off
    blog_id: DocField[str] = DocField()
    # fmt: on


class SubGroupMetadata(BaseMetadata):
    """YAML frontmatter of the SubGroup level."""

    pass


class BlogMetadata(BaseMetadata):
    """YAML frontmatter of the Blog level."""

    pass


# ============================================================================
# Property — visible markdown content
# ============================================================================


class BaseProperty(BaseModel):
    """Properties shared by SubGroup and Blog."""

    # fmt: off
    h1: DocField[str] = DocField()
    topic: DocField[str] = DocField()
    update_at: DocField[date] = DocField()
    link: DocField[Link] = DocField()
    body: DocField[str] = DocField()
    # fmt: on


class GroupProperty(BaseModel):
    """Group-level properties: organizational only, just a title and a body."""

    # fmt: off
    h1: DocField[str] = DocField()
    body: DocField[str] = DocField()
    # fmt: on


class SubGroupProperty(BaseProperty):
    """SubGroup-level properties, including the table of contents."""

    # fmt: off
    toc: DocField[list[Link]] = DocField()
    # fmt: on


class BlogProperty(BaseProperty):
    """Blog-level properties, with an extra author field."""

    # fmt: off
    author: DocField[str] = DocField()
    # fmt: on


# ============================================================================
# Doc — parse results
# ============================================================================


class GroupDoc(BaseModel):
    """Parse result of the Group level. No metadata, not built."""

    # fmt: off
    prop: GroupProperty = GroupProperty()
    # fmt: on


class SubGroupDoc(BaseModel):
    """Parse result of the SubGroup level."""

    # fmt: off
    metadata: SubGroupMetadata = SubGroupMetadata()
    prop: SubGroupProperty = SubGroupProperty()
    # fmt: on


class BlogDoc(BaseModel):
    """Parse result of the Blog level."""

    # fmt: off
    metadata: BlogMetadata = BlogMetadata()
    prop: BlogProperty = BlogProperty()
    # fmt: on

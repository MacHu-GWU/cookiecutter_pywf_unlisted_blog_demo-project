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
# Metadata — YAML front matter (only SubGroup and Blog have it)
# ============================================================================


class BaseMetadata(BaseModel):
    """
    YAML front matter fields shared by SubGroup and Blog.

    Everything structured about a document lives here; the markdown body holds
    only what the author writes. The public link is not a field: it is
    derived from ``blog_id`` and the config, and the build writes it into the
    body as the local link line (see :mod:`.local_link`).
    """

    # fmt: off
    blog_id: DocField[str] = DocField()  #: Permanent random ID.
    description: DocField[str] = DocField()  #: One or two sentences on what the document covers.
    created_at: DocField[date] = DocField()  #: Day the document was created.
    updated_at: DocField[date] = DocField()  #: Last day the body changed.
    # fmt: on


class SubGroupMetadata(BaseMetadata):
    """YAML front matter of the SubGroup level."""

    pass


class BlogMetadata(BaseMetadata):
    """
    YAML front matter of the Blog level, with an extra author field and the
    optional draft flag.

    ``draft`` is the one optional field: absent means VALID ``False``, so it
    never shows up as a problem in ``check``. A draft still gets a
    ``blog_id`` and is still checked, but it is not built, not listed in its
    subgroup's 文章目录 or AI reader prompt, and not in ``llms.txt``.
    """

    # fmt: off
    author: DocField[str] = DocField()  #: Author name shown on the page.
    draft: DocField[bool] = DocField(status=FieldStatusEnum.VALID, value=False)  #: ``True`` keeps the post unpublished.
    # fmt: on

    @property
    def is_draft(self) -> bool:
        """``True`` only for a VALID ``draft: true``."""
        return self.draft.is_valid and self.draft.value is True


# ============================================================================
# Property — visible markdown content
# ============================================================================


class BaseProperty(BaseModel):
    """The markdown part of a document: the H1 title and the body."""

    # fmt: off
    h1: DocField[str] = DocField()  #: The single H1 title.
    body: DocField[str] = DocField()  #: Everything after the H1, byte for byte.
    # fmt: on


class GroupProperty(BaseProperty):
    """Group-level properties: organizational only, just a title and a body."""

    pass


class SubGroupProperty(BaseProperty):
    """SubGroup-level properties, including the table of contents."""

    # fmt: off
    toc: DocField[list[Link]] = DocField()  #: Entries of the generated 文章目录 section.
    # fmt: on


class BlogProperty(BaseProperty):
    """Blog-level properties."""

    pass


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

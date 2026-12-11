# -*- coding: utf-8 -*-

"""
Parser for blog documents. **Never raises** (except at the I/O layer).

Three public functions: :func:`parse_group`, :func:`parse_subgroup`,
:func:`parse_blog`. Each takes a markdown string and returns the matching Doc
model. Every field is tri-state (:class:`~.models.FieldStatusEnum`), so a
result comes back however "broken" the document is.
"""

from __future__ import annotations

import typing as T
import re
from datetime import date

from .constants import BLOG_ID_CHARSET
from .constants import BLOG_ID_LENGTH
from .constants import INDEX_PAGE_TOC_HEADING
from .constants import PropertyKeyEnum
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

_BLOG_ID_CHARSET_SET = frozenset(BLOG_ID_CHARSET)

# Search limit for the closing `---` of the frontmatter.
# Why 30: the frontmatter usually holds only the blog_id line (3 lines with the
# delimiters), but leaves room for fields that may be added later (tags /
# category / ...). 30 lines is far more than needed, and avoids scanning tens
# of thousands of lines in a large file that has no closing `---`.
_FRONTMATTER_SEARCH_LIMIT = 30

_BLOG_ID_FRONTMATTER_RE = re.compile(r"^blog_id\s*:\s*(\S+)\s*$")

# Generic blockquote field: `> - **<key>**: <value>`. <key> contains no `*`.
_QUOTE_FIELD_RE = re.compile(r"^>\s*-\s*\*\*([^*]+)\*\*\s*[:：]\s*(.*?)\s*$")

# Markdown link: `[text](url)`.
_LINK_RE = re.compile(r"^\[([^\]]*)\]\(([^)]+)\)$")

# TOC entry: `- [title](url)`.
_TOC_ENTRY_RE = re.compile(r"^-\s*\[([^\]]*)\]\(([^)]+)\)$")

# Blockquote field name (Chinese) -> attribute name.
_QUOTE_KEY_TO_FIELD: T.Dict[str, str] = {
    PropertyKeyEnum.topic.value: "topic",
    PropertyKeyEnum.author.value: "author",
    PropertyKeyEnum.update_at.value: "update_at",
    PropertyKeyEnum.link.value: "link",
}

_TOC_HEADING_LINE = f"## {INDEX_PAGE_TOC_HEADING}"


# ============================================================================
# Internal: shared raw parse
# ============================================================================


class _RawParts(T.NamedTuple):
    # fmt: off
    blog_id_raw: str | None
    h1_raw: str | None
    quote_raw: dict[str, str]
    body: str
    # fmt: on


def _extract_frontmatter(
    stripped: list[str],
    cursor: int,
) -> tuple[str | None, int]:
    """Extract ``blog_id`` from the ``---`` fenced block.

    :returns: ``(blog_id_raw, new_cursor)``. If there is no closing ``---``,
        returns ``(None, original cursor)``, treated as no frontmatter.
    """
    if not stripped or stripped[cursor] != "---":
        return None, cursor

    blog_id_raw: str | None = None
    close_idx: int | None = None
    limit = min(len(stripped), _FRONTMATTER_SEARCH_LIMIT + 1)
    for i in range(cursor + 1, limit):
        if stripped[i] == "---":
            close_idx = i
            break
        m = _BLOG_ID_FRONTMATTER_RE.match(stripped[i])
        if m:
            blog_id_raw = m.group(1)

    if close_idx is not None:
        return blog_id_raw, close_idx + 1
    return None, cursor


def _extract_h1(
    stripped: list[str],
    cursor: int,
) -> tuple[str | None, int]:
    """Skip blank lines, then extract the ``# ...`` title line.

    :returns: ``(h1_raw, new_cursor)``.
    """
    while cursor < len(stripped) and stripped[cursor] == "":
        cursor += 1
    if cursor < len(stripped) and stripped[cursor].startswith("# "):
        return stripped[cursor][2:], cursor + 1
    return None, cursor


def _extract_quote_fields(
    stripped: list[str],
    cursor: int,
) -> tuple[dict[str, str], int]:
    """Skip blank lines, then extract blockquote property lines (``> - **key**: value``).

    :returns: ``(field_map, new_cursor)``.
    """
    while cursor < len(stripped) and stripped[cursor] == "":
        cursor += 1
    quote_raw: dict[str, str] = {}
    while cursor < len(stripped) and stripped[cursor].startswith(">"):
        m = _QUOTE_FIELD_RE.match(stripped[cursor])
        if m:
            key = m.group(1).strip()
            value = m.group(2)
            field_name = _QUOTE_KEY_TO_FIELD.get(key)
            if field_name and field_name not in quote_raw:
                quote_raw[field_name] = value
        cursor += 1
    return quote_raw, cursor


def _compute_body(text: str, raw_lines: list[str], cursor: int) -> str:
    """Locate the body start from the raw length of all lines before ``cursor``, and slice off the rest."""
    body_offset = sum(len(line) for line in raw_lines[:cursor])
    return text[body_offset:]


def _parse_raw(text: str) -> _RawParts:
    """
    Extract the raw parts of a markdown text, in this order:

    1. Frontmatter (``---`` fenced, scanned for ``blog_id``).
    2. H1 (``# ...``).
    3. Blockquote (``> - **key**: value``).
    4. Body (the remaining characters, byte-for-byte as is).
    """
    # keepends=True keeps each line's original line ending (LF / CRLF), so
    # body_offset can be computed exactly with sum(len(line)). The body keeps
    # its original format, and a parser -> emitter round trip adds no
    # line-ending differences.
    raw_lines = text.splitlines(keepends=True)
    stripped = [ln.rstrip("\r\n") for ln in raw_lines]

    blog_id_raw, cursor = _extract_frontmatter(stripped, 0)
    h1_raw, cursor = _extract_h1(stripped, cursor)
    quote_raw, cursor = _extract_quote_fields(stripped, cursor)
    body = _compute_body(text, raw_lines, cursor)

    return _RawParts(
        blog_id_raw=blog_id_raw,
        h1_raw=h1_raw,
        quote_raw=quote_raw,
        body=body,
    )


# ============================================================================
# Internal: TOC split (body -> body_before_toc + toc_links)
# ============================================================================


def _split_toc(body: str) -> tuple[str, list[str] | None]:
    """
    Split the ``## 文章目录`` section out of the body.

    Returns ``(body_before_toc, toc_raw_lines)``.
    - If the body has no ``## 文章目录``, returns ``(body, None)``.
    - If found, ``toc_raw_lines`` are all non-blank lines after the heading
      line (stripped).
    """
    lines = body.splitlines(keepends=True)
    stripped = [ln.rstrip("\r\n") for ln in lines]

    toc_idx: int | None = None
    for i, ln in enumerate(stripped):
        if ln.strip() == _TOC_HEADING_LINE:
            toc_idx = i
            break

    if toc_idx is None:
        return body, None

    # body = the part before the heading line (byte-level)
    body_before_offset = sum(len(line) for line in lines[:toc_idx])
    body_before = body[:body_before_offset]

    # toc entries = non-blank lines after the heading line
    toc_raw_lines = [
        stripped[j] for j in range(toc_idx + 1, len(stripped)) if stripped[j].strip()
    ]

    return body_before, toc_raw_lines


# ============================================================================
# Internal: field builders (raw -> DocField)
# ============================================================================


def _build_blog_id(raw: str | None) -> DocField[str]:
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    if len(raw) == BLOG_ID_LENGTH and all(ch in _BLOG_ID_CHARSET_SET for ch in raw):
        return DocField(status=FieldStatusEnum.VALID, raw=raw, value=raw)
    return DocField(
        status=FieldStatusEnum.INVALID,
        raw=raw,
        error=f"not a valid blog_id (charset/length): {raw!r}",
    )


def _build_h1(raw: str | None) -> DocField[str]:
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    value = raw.strip()
    if not value:
        return DocField(status=FieldStatusEnum.INVALID, raw=raw, error="empty H1")
    return DocField(status=FieldStatusEnum.VALID, raw=raw, value=value)


def _build_nonempty_str(raw: str | None, name: str) -> DocField[str]:
    """Generic builder for non-empty string fields (topic, author)."""
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    value = raw.strip()
    if not value:
        return DocField(status=FieldStatusEnum.INVALID, raw=raw, error=f"empty {name}")
    return DocField(status=FieldStatusEnum.VALID, raw=raw, value=value)


def _build_update_at(raw: str | None) -> DocField[date]:
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    text = raw.strip()
    try:
        d = date.fromisoformat(text)
    except ValueError as e:
        return DocField(
            status=FieldStatusEnum.INVALID,
            raw=raw,
            error=f"not a valid YYYY-MM-DD date: {text!r} ({e})",
        )
    return DocField(status=FieldStatusEnum.VALID, raw=raw, value=d)


def _build_link(raw: str | None) -> DocField[Link]:
    """Parse ``[title](url)`` → ``DocField[Link]``."""
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    text = raw.strip()
    m = _LINK_RE.match(text)
    if not m:
        return DocField(
            status=FieldStatusEnum.INVALID,
            raw=raw,
            error=f"not a markdown link `[text](url)`: {text!r}",
        )
    title = m.group(1)
    url = m.group(2)
    if not url.startswith(("http://", "https://")):
        return DocField(
            status=FieldStatusEnum.INVALID,
            raw=raw,
            error=f"link URL not http(s): {url!r}",
        )
    return DocField(
        status=FieldStatusEnum.VALID,
        raw=raw,
        value=Link(title=title, url=url),
    )


def _build_body(raw: str) -> DocField[str]:
    """Body field: VALID if non-empty, MISSING if empty."""
    if not raw:
        return DocField(status=FieldStatusEnum.MISSING)
    return DocField(status=FieldStatusEnum.VALID, raw=raw, value=raw)


def _build_toc(toc_raw_lines: list[str] | None) -> DocField[list[Link]]:
    """
    Parse the list of TOC entries.

    - ``None`` -> MISSING (the body has no ``## 文章目录``).
    - Heading found but no entries -> VALID, with an empty list as value.
    - Otherwise parse each ``- [title](url)`` line, ignoring lines that do
      not match.
    """
    if toc_raw_lines is None:
        return DocField(status=FieldStatusEnum.MISSING)
    links: list[Link] = []
    for line in toc_raw_lines:
        m = _TOC_ENTRY_RE.match(line.strip())
        if m:
            links.append(Link(title=m.group(1), url=m.group(2)))
    raw_text = "\n".join(toc_raw_lines)
    return DocField(status=FieldStatusEnum.VALID, raw=raw_text, value=links)


# ============================================================================
# Public API
# ============================================================================


def parse_group(content: str) -> GroupDoc:
    """Parse Group-level markdown. Never raises.

    A Group exists only for organization and takes no part in the build.
    Only the H1 title and the body are parsed; frontmatter and blockquote
    are ignored.
    """
    raw = _parse_raw(content)
    return GroupDoc(
        prop=GroupProperty(
            h1=_build_h1(raw.h1_raw),
            body=_build_body(raw.body),
        ),
    )


def parse_subgroup(content: str) -> SubGroupDoc:
    """Parse SubGroup-level markdown. Never raises."""
    raw = _parse_raw(content)
    body_before, toc_raw_lines = _split_toc(raw.body)
    return SubGroupDoc(
        metadata=SubGroupMetadata(blog_id=_build_blog_id(raw.blog_id_raw)),
        prop=SubGroupProperty(
            h1=_build_h1(raw.h1_raw),
            topic=_build_nonempty_str(raw.quote_raw.get("topic"), "topic"),
            update_at=_build_update_at(raw.quote_raw.get("update_at")),
            link=_build_link(raw.quote_raw.get("link")),
            body=_build_body(body_before),
            toc=_build_toc(toc_raw_lines),
        ),
    )


def parse_blog(content: str) -> BlogDoc:
    """Parse Blog-level markdown. Never raises."""
    raw = _parse_raw(content)
    return BlogDoc(
        metadata=BlogMetadata(blog_id=_build_blog_id(raw.blog_id_raw)),
        prop=BlogProperty(
            h1=_build_h1(raw.h1_raw),
            topic=_build_nonempty_str(raw.quote_raw.get("topic"), "topic"),
            author=_build_nonempty_str(raw.quote_raw.get("author"), "author"),
            update_at=_build_update_at(raw.quote_raw.get("update_at")),
            link=_build_link(raw.quote_raw.get("link")),
            body=_build_body(raw.body),
        ),
    )

# -*- coding: utf-8 -*-

"""
Parser for blog documents. **Never raises** (except at the I/O layer).

Three public functions: :func:`parse_group`, :func:`parse_subgroup`,
:func:`parse_blog`. Each takes a markdown string and returns the matching Doc
model. Every field is tri-state (:class:`~.models.FieldStatusEnum`), so a
result comes back however "broken" the document is.

A document is: YAML front matter (subgroup and blog only), one H1, then the
body. All structured fields live in the front matter; the body is kept byte for
byte.
"""

from __future__ import annotations

import typing as T
import re
from datetime import date
from datetime import datetime

import yaml

from .constants import AI_READER_BASE_URL
from .constants import BLOG_ID_CHARSET
from .constants import BLOG_ID_LENGTH
from .constants import FRONTMATTER_DELIMITER
from .constants import INDEX_PAGE_TOC_HEADING
from .constants import MetadataKeyEnum
from .local_link import strip_local_link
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

# Search limit for the closing `---` of the front matter. The front matter holds
# five short fields; 30 lines leaves room and avoids scanning a large file that
# has no closing `---`.
_FRONTMATTER_SEARCH_LIMIT = 30

# TOC entry: `- [title](url)`.
_TOC_ENTRY_RE = re.compile(r"^-\s*\[([^\]]*)\]\(([^)]+)\)$")

_TOC_HEADING_LINE = f"## {INDEX_PAGE_TOC_HEADING}"


# ============================================================================
# Internal: shared raw parse
# ============================================================================


class _RawParts(T.NamedTuple):
    # fmt: off
    frontmatter: dict[str, T.Any] | None  # None: no front matter block at all
    frontmatter_error: str | None  # set when the block is not a YAML mapping
    h1_raw: str | None
    body: str
    # fmt: on


def _extract_frontmatter(
    stripped: list[str],
    cursor: int,
) -> tuple[dict[str, T.Any] | None, str | None, int]:
    """Parse the ``---`` fenced YAML block at the top of the file.

    :returns: ``(mapping, error, new_cursor)``. ``mapping`` is ``None`` when the
        file has no front matter (no opening ``---``, or no closing ``---``
        within the search limit); ``error`` is set when the block exists but is
        not a YAML mapping.
    """
    if not stripped or stripped[cursor] != FRONTMATTER_DELIMITER:
        return None, None, cursor

    close_idx: int | None = None
    limit = min(len(stripped), _FRONTMATTER_SEARCH_LIMIT + 1)
    for i in range(cursor + 1, limit):
        if stripped[i] == FRONTMATTER_DELIMITER:
            close_idx = i
            break
    if close_idx is None:
        return None, None, cursor

    text = "\n".join(stripped[cursor + 1 : close_idx])
    try:
        data = yaml.safe_load(text)
    # PyYAML raises ValueError / TypeError for some well-formed but impossible
    # values (e.g. the date 2026-13-40), not only YAMLError.
    except (yaml.YAMLError, ValueError, TypeError) as e:
        return {}, f"front matter is not valid YAML: {e}", close_idx + 1
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return {}, "front matter is not a YAML mapping", close_idx + 1
    return data, None, close_idx + 1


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


def _compute_body(text: str, raw_lines: list[str], cursor: int) -> str:
    """Locate the body start from the raw length of all lines before ``cursor``, and slice off the rest."""
    body_offset = sum(len(line) for line in raw_lines[:cursor])
    return text[body_offset:]


def _parse_raw(text: str) -> _RawParts:
    """
    Extract the raw parts of a markdown text, in this order:

    1. Front matter (``---`` fenced YAML).
    2. H1 (``# ...``).
    3. Body (the remaining characters, byte-for-byte as is).
    """
    # keepends=True keeps each line's original line ending (LF / CRLF), so the
    # body offset can be computed exactly with sum(len(line)). The body keeps
    # its original format, and a parser -> emitter round trip adds no
    # line-ending differences.
    raw_lines = text.splitlines(keepends=True)
    stripped = [ln.rstrip("\r\n") for ln in raw_lines]

    frontmatter, frontmatter_error, cursor = _extract_frontmatter(stripped, 0)
    h1_raw, cursor = _extract_h1(stripped, cursor)
    body = _compute_body(text, raw_lines, cursor)

    return _RawParts(
        frontmatter=frontmatter,
        frontmatter_error=frontmatter_error,
        h1_raw=h1_raw,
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


def _invalid(raw: T.Any, error: str) -> DocField:
    return DocField(
        status=FieldStatusEnum.INVALID,
        raw=None if raw is None else str(raw),
        error=error,
    )


def _build_blog_id(raw: T.Any) -> DocField[str]:
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    # A blog_id made only of digits would load as an int; compare as text.
    text = str(raw)
    if len(text) == BLOG_ID_LENGTH and all(ch in _BLOG_ID_CHARSET_SET for ch in text):
        return DocField(status=FieldStatusEnum.VALID, raw=text, value=text)
    return _invalid(text, f"not a valid blog_id (charset/length): {text!r}")


def _build_h1(raw: str | None) -> DocField[str]:
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    value = raw.strip()
    if not value:
        return DocField(status=FieldStatusEnum.INVALID, raw=raw, error="empty H1")
    return DocField(status=FieldStatusEnum.VALID, raw=raw, value=value)


def _build_nonempty_str(raw: T.Any, name: str) -> DocField[str]:
    """Generic builder for non-empty string fields (description, author)."""
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    if not isinstance(raw, str):
        return _invalid(raw, f"{name} is not a string: {raw!r}")
    value = raw.strip()
    if not value:
        return _invalid(raw, f"empty {name}")
    return DocField(status=FieldStatusEnum.VALID, raw=raw, value=value)


def _build_date(raw: T.Any, name: str) -> DocField[date]:
    """``YYYY-MM-DD``, quoted (a string) or unquoted (YAML loads a date)."""
    if raw is None:
        return DocField(status=FieldStatusEnum.MISSING)
    if isinstance(raw, datetime):
        return _invalid(raw, f"{name} must be a date without a time: {raw!r}")
    if isinstance(raw, date):
        return DocField(status=FieldStatusEnum.VALID, raw=raw.isoformat(), value=raw)
    text = str(raw).strip()
    try:
        d = date.fromisoformat(text)
    except ValueError as e:
        return _invalid(raw, f"{name} is not a valid YYYY-MM-DD date: {text!r} ({e})")
    return DocField(status=FieldStatusEnum.VALID, raw=text, value=d)


def _build_draft(raw: T.Any) -> DocField[bool]:
    """Optional: absent is VALID ``False``; only a YAML boolean is accepted."""
    if raw is None:
        return DocField(status=FieldStatusEnum.VALID, value=False)
    if isinstance(raw, bool):
        return DocField(status=FieldStatusEnum.VALID, raw=str(raw).lower(), value=raw)
    return _invalid(raw, f"draft must be true or false: {raw!r}")


def _metadata_kwargs(raw: _RawParts, with_author: bool) -> dict[str, DocField]:
    """Build every metadata field from the front matter."""
    keys = [
        MetadataKeyEnum.blog_id,
        MetadataKeyEnum.description,
        MetadataKeyEnum.created_at,
        MetadataKeyEnum.updated_at,
    ]
    if with_author:
        keys.append(MetadataKeyEnum.author)
        keys.append(MetadataKeyEnum.draft)
    if raw.frontmatter_error is not None:
        # A broken block makes every field unreadable; report it on each one.
        return {k.value: _invalid(None, raw.frontmatter_error) for k in keys}
    fm = raw.frontmatter or {}
    kwargs: dict[str, DocField] = {
        MetadataKeyEnum.blog_id.value: _build_blog_id(
            fm.get(MetadataKeyEnum.blog_id.value)
        ),
        MetadataKeyEnum.description.value: _build_nonempty_str(
            fm.get(MetadataKeyEnum.description.value), "description"
        ),
        MetadataKeyEnum.created_at.value: _build_date(
            fm.get(MetadataKeyEnum.created_at.value), "created_at"
        ),
        MetadataKeyEnum.updated_at.value: _build_date(
            fm.get(MetadataKeyEnum.updated_at.value), "updated_at"
        ),
    }
    if with_author:
        kwargs[MetadataKeyEnum.author.value] = _build_nonempty_str(
            fm.get(MetadataKeyEnum.author.value), "author"
        )
        kwargs[MetadataKeyEnum.draft.value] = _build_draft(
            fm.get(MetadataKeyEnum.draft.value)
        )
    return kwargs


def _build_body(raw: str) -> DocField[str]:
    """
    Body field: VALID if it has any non-blank text, MISSING otherwise (a body
    that is only blank lines, or only the build's local link line, counts as
    empty; the text is still kept, so a write-back does not drop the link).

    INVALID if it contains a hand-written AI reader link: the build adds that
    link to every page, so one in the source would show up twice and go stale.
    The value is kept, so the emitter writes the body back unchanged.
    """
    if not strip_local_link(raw).strip():
        if not raw.strip():
            return DocField(status=FieldStatusEnum.MISSING)
        return DocField(status=FieldStatusEnum.MISSING, raw=raw, value=raw)
    if AI_READER_BASE_URL in raw:
        return DocField(
            status=FieldStatusEnum.INVALID,
            raw=raw,
            value=raw,
            error="hand-written AI reader link in the body; the build adds it, remove it",
        )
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


def frontmatter_error(content: str) -> str | None:
    """
    Why the front matter of ``content`` cannot be read, or ``None`` if it can
    (or if there is none).

    Code that writes a README back (repair, update-subgroup) must skip
    a file with an unreadable front matter: re-emitting it would drop what the
    author typed, because none of its fields could be parsed.
    """
    return _parse_raw(content).frontmatter_error


def parse_group(content: str) -> GroupDoc:
    """Parse Group-level markdown. Never raises.

    A Group exists only for organization and takes no part in the build.
    Only the H1 title and the body are parsed; a front matter block, if any,
    is skipped.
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
        metadata=SubGroupMetadata(**_metadata_kwargs(raw, with_author=False)),
        prop=SubGroupProperty(
            h1=_build_h1(raw.h1_raw),
            body=_build_body(body_before),
            toc=_build_toc(toc_raw_lines),
        ),
    )


def parse_blog(content: str) -> BlogDoc:
    """Parse Blog-level markdown. Never raises."""
    raw = _parse_raw(content)
    return BlogDoc(
        metadata=BlogMetadata(**_metadata_kwargs(raw, with_author=True)),
        prop=BlogProperty(
            h1=_build_h1(raw.h1_raw),
            body=_build_body(raw.body),
        ),
    )

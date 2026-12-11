# -*- coding: utf-8 -*-

"""
博客文档 parse 模块. **永不抛** (除 I/O 层).

三个公开函数: :func:`parse_group`, :func:`parse_subgroup`, :func:`parse_blog`,
输入都是 markdown 字符串, 输出对应的 Doc 模型. 每个字段都是三态
(:class:`~.models.FieldStatusEnum`), 文档怎么 "坏" 都能返回结果.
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

# Frontmatter 闭合 `---` 的搜索上限.
# 为什么是 30: frontmatter 通常只有 blog_id 一行 (3 行含分隔符), 但预留空间给
# 未来可能加入的字段 (tags / category / …). 30 行远超实际需要, 同时避免在
# 一个无闭合 `---` 的大文件里白扫几万行.
_FRONTMATTER_SEARCH_LIMIT = 30

_BLOG_ID_FRONTMATTER_RE = re.compile(r"^blog_id\s*:\s*(\S+)\s*$")

# 通用 blockquote 字段: `> - **<key>**: <value>`. <key> 不含 `*`.
_QUOTE_FIELD_RE = re.compile(r"^>\s*-\s*\*\*([^*]+)\*\*\s*[:：]\s*(.*?)\s*$")

# Markdown link: `[text](url)`.
_LINK_RE = re.compile(r"^\[([^\]]*)\]\(([^)]+)\)$")

# TOC 条目: `- [title](url)`.
_TOC_ENTRY_RE = re.compile(r"^-\s*\[([^\]]*)\]\(([^)]+)\)$")

# blockquote 字段名 (中文) → 属性名.
_QUOTE_KEY_TO_FIELD: T.Dict[str, str] = {
    PropertyKeyEnum.topic.value: "topic",
    PropertyKeyEnum.author.value: "author",
    PropertyKeyEnum.update_at.value: "update_at",
    PropertyKeyEnum.link.value: "link",
}

_TOC_HEADING_LINE = f"## {INDEX_PAGE_TOC_HEADING}"


# ============================================================================
# 内部: 共享 raw parse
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
    """从 ``---`` 包络中提取 ``blog_id``.

    :returns: ``(blog_id_raw, new_cursor)``. 如果无闭合 ``---``,
        返回 ``(None, 原 cursor)`` — 视为没有 frontmatter.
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
    """跳过空行后提取 ``# ...`` 标题行.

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
    """跳过空行后提取 blockquote 属性行 (``> - **key**: value``).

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
    """用 cursor 之前所有行的原始字节长度定位 body 起始偏移, 切出剩余文本."""
    body_offset = sum(len(line) for line in raw_lines[:cursor])
    return text[body_offset:]


def _parse_raw(text: str) -> _RawParts:
    """
    从 markdown 文本提取原始片段. 解析顺序:

    1. Frontmatter (``---`` 包络, 扫 ``blog_id``).
    2. H1 (``# ...``).
    3. Blockquote (``> - **key**: value``).
    4. Body (余下字符, 字节级原样).
    """
    # keepends=True 保留每行原始换行符 (LF / CRLF), 这样后面算 body_offset
    # 时可以用 sum(len(line)) 精确还原字节偏移, 让 body 部分保持原始格式,
    # 避免 parser → emitter 往返时引入不必要的换行差异.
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
# 内部: TOC 拆分 (body → body_before_toc + toc_links)
# ============================================================================


def _split_toc(body: str) -> tuple[str, list[str] | None]:
    """
    从 body 中拆出 ``## 文章目录`` section.

    返回 ``(body_before_toc, toc_raw_lines)``.
    - 如果 body 中没有 ``## 文章目录``, 返回 ``(body, None)``.
    - 如果找到, ``toc_raw_lines`` 是标题行之后的所有非空行 (stripped).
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

    # body = 标题行之前的部分 (字节级)
    body_before_offset = sum(len(line) for line in lines[:toc_idx])
    body_before = body[:body_before_offset]

    # toc entries = 标题行之后的非空行
    toc_raw_lines = [
        stripped[j] for j in range(toc_idx + 1, len(stripped)) if stripped[j].strip()
    ]

    return body_before, toc_raw_lines


# ============================================================================
# 内部: field builders (raw → DocField)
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
    """通用非空字符串字段 builder (topic, author)."""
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
    """Body 字段: 非空为 VALID, 空为 MISSING."""
    if not raw:
        return DocField(status=FieldStatusEnum.MISSING)
    return DocField(status=FieldStatusEnum.VALID, raw=raw, value=raw)


def _build_toc(toc_raw_lines: list[str] | None) -> DocField[list[Link]]:
    """
    Parse TOC 条目列表.

    - ``None`` → MISSING (body 中没有 ``## 文章目录``).
    - 找到标题但条目为空 → VALID, value 为空列表.
    - 正常解析每行 ``- [title](url)``, 忽略不匹配的行.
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
# 公开 API
# ============================================================================


def parse_group(content: str) -> GroupDoc:
    """Parse Group 层级 markdown. 永不抛.

    Group 纯粹是组织用途, 不参与构建.
    只解析 H1 标题和 body, 忽略 frontmatter 和 blockquote.
    """
    raw = _parse_raw(content)
    return GroupDoc(
        prop=GroupProperty(
            h1=_build_h1(raw.h1_raw),
            body=_build_body(raw.body),
        ),
    )


def parse_subgroup(content: str) -> SubGroupDoc:
    """Parse SubGroup 层级 markdown. 永不抛."""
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
    """Parse Blog 层级 markdown. 永不抛."""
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

# -*- coding: utf-8 -*-

"""
The page header, share text and <head> tags the build adds around a post.

Layer: L5 page artifacts. I/O: none (pure).

The generated part of a published page: everything the builder adds around
the author's markdown.

A page reads, top to bottom:

1. the H1 (from the markdown),
2. the page info widget, one card made of:

   - a list of rows: 主题 (description), 作者, 发布于, 更新于, the page's own
     link, and the 📖🤖 AI 伴读 link (:mod:`.m51_ai_reader`) as the last,
     highlighted row;
   - a button bar: the ``blog_id``, copy the page link, copy the raw markdown
     link, copy the share text, open the raw markdown;

3. the table of contents and the body (from the markdown).

The widget comes from :func:`render_page_header_html`, which the renderer
inserts right after the H1. :func:`render_share_text` is the same rows as
markdown, under the H1, for the ``Copy share text`` button.
:func:`render_head_html` adds tags to ``<head>``. Nothing here is ever written
to the source ``README.md``.

The button labels stay in English (they are identifiers and URLs, read the same
way in any language); the row labels and the AI reader text follow the content
language.
"""

from __future__ import annotations

import dataclasses
import html

from .constants import AI_READER_BADGE
from .constants import AI_READER_BLOG_LABEL
from .constants import AI_READER_LINK_TEXT
from .constants import AI_READER_SUBGROUP_LABEL
from .constants import PAGE_INFO_LABEL_AUTHOR
from .constants import PAGE_INFO_LABEL_BLOG_LINK
from .constants import PAGE_INFO_LABEL_CREATED_AT
from .constants import PAGE_INFO_LABEL_DESCRIPTION
from .constants import PAGE_INFO_LABEL_SUBGROUP_LINK
from .constants import PAGE_INFO_LABEL_UPDATED_AT
from .constants import RAW_MD_FILENAME
from .m11_models import BaseMetadata
from .m11_models import DocField
from .m11_models import Link
from .m11_models import PageKindEnum
from .m13_urls import build_blog_md_url
from .m13_urls import build_blog_url
from .m51_ai_reader import build_blog_ai_reader_url
from .m51_ai_reader import build_subgroup_ai_reader_url


@dataclasses.dataclass(frozen=True)
class PageSpec:
    """
    Everything the builder knows about one page beyond its markdown. Picklable,
    so it can be sent to a worker process.
    """

    # fmt: off
    kind: PageKindEnum  #: Blog or subgroup.
    blog_id: str  #: The page's ``blog_id``.
    page_url: str  #: Public URL of ``index.html``.
    md_url: str  #: Public URL of ``index.md``.
    ai_reader_url: str  #: The AI reader deep link.
    title: str = ""  #: The H1 text; empty if not VALID.
    description: str = ""  #: From the front matter; empty if not VALID.
    author: str = ""  #: Blog only; empty if not VALID.
    created_at: str = ""  #: ``YYYY-MM-DD``; empty if not VALID.
    updated_at: str = ""  #: ``YYYY-MM-DD``; empty if not VALID.
    toc: list[Link] | None = None  #: Subgroup only: the 文章目录, rendered at build time.

    # fmt: on


def _link_label(spec: PageSpec) -> str:
    if spec.kind is PageKindEnum.subgroup:
        return PAGE_INFO_LABEL_SUBGROUP_LINK
    return PAGE_INFO_LABEL_BLOG_LINK


def _ai_reader_label(spec: PageSpec) -> str:
    if spec.kind is PageKindEnum.subgroup:
        return AI_READER_SUBGROUP_LABEL
    return AI_READER_BLOG_LABEL


def _text_rows(spec: PageSpec) -> list[tuple[str, str]]:
    """``(label, value)`` of the plain text rows; empty values are dropped."""
    rows = [
        (PAGE_INFO_LABEL_DESCRIPTION, spec.description),
        (PAGE_INFO_LABEL_AUTHOR, spec.author),
        (PAGE_INFO_LABEL_CREATED_AT, spec.created_at),
        (PAGE_INFO_LABEL_UPDATED_AT, spec.updated_at),
    ]
    return [(label, value) for label, value in rows if value]


def _row(label: str, value_html: str, css_class: str = "") -> str:
    class_attr = f' class="{css_class}"' if css_class else ""
    return (
        f'<li{class_attr}><span class="ub-key">{html.escape(label)}</span>'
        f'<span class="ub-val">{value_html}</span></li>'
    )


def _info_list(spec: PageSpec) -> str:
    rows = [_row(label, html.escape(value)) for label, value in _text_rows(spec)]
    page_url = html.escape(spec.page_url)
    rows.append(_row(_link_label(spec), f'<a href="{page_url}">{page_url}</a>'))
    ai_href = html.escape(spec.ai_reader_url)
    rows.append(
        '<li class="ub-ai-reader">'
        f'<span class="ub-key ub-ai-badge">{html.escape(AI_READER_BADGE)}</span>'
        '<span class="ub-val">'
        f'<span class="ub-ai-label">{html.escape(_ai_reader_label(spec))}</span> '
        f'<a href="{ai_href}" target="_blank" rel="noopener noreferrer">'
        f"{html.escape(AI_READER_LINK_TEXT)}</a>"
        "</span></li>"
    )
    return '<ul class="ub-info">\n' + "\n".join(rows) + "\n</ul>\n"


def _chip_button(copy: str, label: str, title: str) -> str:
    return (
        f'<button type="button" class="ub-chip ub-copy" data-copy="{html.escape(copy)}" '
        f'data-copied="Copied" title="{html.escape(title)}">{label}</button>'
    )


def _button_bar(spec: PageSpec) -> str:
    blog_id = html.escape(spec.blog_id)
    buttons = [
        _chip_button(spec.blog_id, f"ID <code>{blog_id}</code>", "Copy the blog_id"),
        _chip_button(
            spec.page_url, "Copy link", f"Copy the link to this page, {spec.page_url}"
        ),
        _chip_button(
            spec.md_url,
            "Copy raw link",
            f"Copy the link to this page's raw markdown, {spec.md_url} (for AI)",
        ),
        _chip_button(
            render_share_text(spec),
            "Copy share text",
            "Copy the title, the info rows and the link as markdown, to send to someone",
        ),
        f'<a class="ub-chip" href="{RAW_MD_FILENAME}" title="Open the raw markdown">raw ↗</a>',
    ]
    return '<div class="ub-chips">\n' + "\n".join(buttons) + "\n</div>\n"


def render_share_text(spec: PageSpec) -> str:
    """
    The page info as markdown, under the H1, for pasting into a chat or a note::

        # <title>

        - 主题: <description>
        - 作者: <author>
        - 发布于: <created_at>
        - 更新于: <updated_at>
        - 本文链接: <page_url>

    Rows with an empty value are left out, and so is the heading when the
    title is empty. The AI reader link is left out too: the text names this
    page only, and the recipient finds the AI reader on the page itself.
    """
    lines: list[str] = []
    if spec.title:
        lines.extend([f"# {spec.title}", ""])
    for label, value in _text_rows(spec):
        lines.append(f"- {label}: {value}")
    lines.append(f"- {_link_label(spec)}: {spec.page_url}")
    return "\n".join(lines) + "\n"


def render_page_header_html(spec: PageSpec) -> str:
    """
    The page info widget inserted right after the H1: a card holding the info
    rows (主题, 作者, 发布于, 更新于, the page link, 📖🤖 AI 伴读) and the
    button bar.
    """
    return (
        '<header class="ub-page-header">\n'
        + _info_list(spec)
        + _button_bar(spec)
        + "</header>\n"
    )


def render_head_html(spec: PageSpec) -> str:
    """
    Extra ``<head>`` tags:

    - a ``rel="alternate"`` link, so an agent that fetched the HTML finds the
      raw markdown;
    - the description, for search-free link previews;
    - Open Graph tags (``og:title``, ``og:description``, ``og:type``,
      ``og:url``), so a link pasted into a chat app shows a proper card.
      ``og:url`` is the page's own URL: it names no other page.
    """
    tags = [f'<link rel="alternate" type="text/markdown" href="{RAW_MD_FILENAME}">']
    if spec.description:
        tags.append(
            f'<meta name="description" content="{html.escape(spec.description)}">'
        )
    if spec.title:
        tags.append(f'<meta property="og:title" content="{html.escape(spec.title)}">')
    if spec.description:
        tags.append(
            f'<meta property="og:description" content="{html.escape(spec.description)}">'
        )
    tags.append('<meta property="og:type" content="article">')
    tags.append(f'<meta property="og:url" content="{html.escape(spec.page_url)}">')
    return "\n".join(tags) + "\n"


def _date_text(field: DocField) -> str:
    return field.value.isoformat() if field.is_valid else ""


def _text(field: DocField) -> str:
    return field.value if field.is_valid else ""


def make_page_spec(
    kind: PageKindEnum,
    blog_id: str,
    metadata: BaseMetadata,
    h1: DocField,
    domain: str,
    prefix: str,
    articles: list[Link] | None = None,
    toc: list[Link] | None = None,
) -> PageSpec:
    """
    Everything the page header needs, computed in the main process (the
    result is picklable, for the build's process pool).

    :param articles: a subgroup's AI reader list
        (:func:`~.m52_toc.build_toc_articles`).
    :param toc: a subgroup's 文章目录 (:func:`~.m52_toc.build_toc_links`).
    """
    md_url = build_blog_md_url(blog_id=blog_id, domain=domain, prefix=prefix)
    if kind is PageKindEnum.subgroup:
        ai_reader_url = build_subgroup_ai_reader_url(articles or [])
    else:
        ai_reader_url = build_blog_ai_reader_url(md_url)
    return PageSpec(
        kind=kind,
        blog_id=blog_id,
        page_url=build_blog_url(blog_id=blog_id, domain=domain, prefix=prefix),
        md_url=md_url,
        ai_reader_url=ai_reader_url,
        title=_text(h1),
        description=_text(metadata.description),
        author=_text(getattr(metadata, "author", DocField())),
        created_at=_date_text(metadata.created_at),
        updated_at=_date_text(metadata.updated_at),
        toc=toc,
    )

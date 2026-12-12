# -*- coding: utf-8 -*-

"""
Markdown -> HTML rendering pipeline.

Input: the markdown text of one blog post (with YAML frontmatter).
Output: a standalone HTML document.

Design notes:

- The YAML frontmatter (the ``---`` fenced block at the very top) is stripped
  before rendering.
- The TOC is generated automatically, **H2 headings only**, and placed right
  after the H1 (and therefore after the generated page header).
- Fenced code blocks with a language tag (``` ```python ```, ``` ```bash ```,
  ...) are handled by our own preprocessor: server-side highlighting with
  Pygments, line numbers (``linenos=table``), and a header bar above the block
  with the language name and a Copy button.
- ``` ```mermaid ``` blocks keep their source text, wrapped in
  ``<pre class="mermaid">``, and are rendered in the browser by mermaid.js.
  Only a page with a diagram loads it, from the shared
  ``../_vendor/mermaid@<version>/mermaid.min.js`` that the build writes next
  to the page folders (no third-party CDN).

External dependencies: ``markdown`` + ``pygments``.
"""

from __future__ import annotations

import html as _html
import importlib.resources
import re

import markdown
from markdown.extensions import Extension
from markdown.extensions.toc import slugify_unicode
from markdown.preprocessors import Preprocessor
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from .constants import MERMAID_VENDOR_PATH


_FRONTMATTER_RE = re.compile(r"\A---\s*\n.*?\n---\s*\n?", re.DOTALL)

# Matches only ```mermaid blocks; handled by a dedicated preprocessor.
_MERMAID_BLOCK_RE = re.compile(
    r"^```mermaid[ \t]*\n(.*?)^```[ \t]*$",
    re.DOTALL | re.MULTILINE,
)

# Matches every other ``` fenced code block. lang allows letters, digits, + and -.
# (mermaid blocks were already stashed by the earlier _MermaidPreprocessor, so
# they never reach this pattern.)
_CODE_BLOCK_RE = re.compile(
    r"^```([\w+\-]*)[ \t]*\n(.*?)^```[ \t]*$",
    re.DOTALL | re.MULTILINE,
)

_H1_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_H1_LINE_RE = re.compile(r"^#\s+\S")

# mermaid.js is vendored, pinned to an exact version
# (:data:`~.constants.MERMAID_VERSION`), and loaded through a path relative to
# the page, so a domain change needs no rebuild of the script reference.
#
# **Why 11:** the mermaid-styles skill that authors use for diagrams treats the
# v11.3 ``@{ shape: ... }`` node syntax as the primary form (older forms like
# ``([...])`` are only the fallback below v11.3). A renderer stuck on 10 would
# fail with a Syntax error on diagrams written to the standard.
#
# To upgrade: replace ``static/mermaid.min.js`` (the ``dist/mermaid.min.js`` of
# the npm package) and ``static/mermaid.LICENSE``, bump ``MERMAID_VERSION``
# and the ``npm:mermaid`` pin in ``mise.toml`` (a test checks they agree),
# then run a full regression (``mise run ulblog-check-mermaid``): extract every ```mermaid block under ``blogs/``,
# ``parse`` and ``render`` each one in the target version, and confirm no
# existing diagram breaks.
_MERMAID_SRC = f"../{MERMAID_VENDOR_PATH}"

_DEFAULT_TITLE = "Ubdemo Blog"

#: The robots directive in every page's ``<head>``. Pages are shared through
#: unguessable URLs, so they must not be indexed by search engines, and
#: crawlers must not follow the links on them.
ROBOTS_META_CONTENT = "noindex,nofollow"

#: The referrer policy in every page's ``<head>``. Readers click external
#: links in the text (and the AI reader link); ``no-referrer`` keeps the page
#: URL (which contains the blog_id) out of third-party logs via the
#: ``Referer`` header.
REFERRER_META_CONTENT = "no-referrer"

# CSS and JS are loaded from separate files, so the Python source does not
# embed large frontend assets. The files live in this package's static/
# directory and are shipped via package-data in pyproject.toml.
_STATIC_PKG = importlib.resources.files(__package__).joinpath("static")
_BASE_CSS = _STATIC_PKG.joinpath("blog.css").read_text(encoding="utf-8")
_COPY_JS = _STATIC_PKG.joinpath("copy.js").read_text(encoding="utf-8")


def strip_frontmatter(content: str) -> str:
    """Strip the YAML frontmatter (fenced by ``---``) at the top and return the rest."""
    return _FRONTMATTER_RE.sub("", content, count=1)


def _insert_toc_marker(md_text: str) -> str:
    """
    Insert a ``[TOC]`` placeholder right after the first H1. Python-Markdown's
    ``toc`` extension replaces ``[TOC]`` in place with the rendered TOC, so
    this function decides where the TOC goes. Without an H1 it goes at the very
    start of the document.
    """
    lines = md_text.split("\n")
    for i, ln in enumerate(lines):
        if _H1_LINE_RE.match(ln):
            new_lines = lines[: i + 1] + ["", "[TOC]", ""] + lines[i + 1 :]
            return "\n".join(new_lines)
    return "[TOC]\n\n" + md_text


def _highlight_code(code: str, lang: str) -> str:
    """Render ``code`` with Pygments into an HTML fragment with line numbers."""
    try:
        lexer = get_lexer_by_name(lang, stripall=False) if lang else TextLexer()
    except ClassNotFound:
        lexer = TextLexer()
    formatter = HtmlFormatter(
        cssclass="codehilite",
        linenos="table",
        wrapcode=False,
    )
    return highlight(code, lexer, formatter)


class _MermaidPreprocessor(Preprocessor):
    """
    Replace ```mermaid blocks with raw HTML placeholders so that the later
    fenced code handling skips them. The placeholders go through
    ``md.htmlStash``: they are not parsed during the Markdown pipeline and are
    swapped back for the real HTML at the end.
    """

    def run(self, lines):
        text = "\n".join(lines)

        def _replace(m: re.Match) -> str:
            mermaid_src = m.group(1).rstrip("\n")
            escaped = _html.escape(mermaid_src, quote=False)
            block_html = f'<pre class="mermaid">\n{escaped}\n</pre>'
            placeholder = self.md.htmlStash.store(block_html)
            return f"\n\n{placeholder}\n\n"

        text = _MERMAID_BLOCK_RE.sub(_replace, text)
        return text.split("\n")


class _FencedCodePreprocessor(Preprocessor):
    """
    Handle ``` ``` fenced code blocks: highlight with Pygments (with line
    numbers) and wrap in a header bar (language name + Copy button). The whole
    block goes into ``md.htmlStash``.

    Must run after ``_MermaidPreprocessor`` (priority 27) and before
    Python-Markdown's built-in ``fenced_code`` (priority 25), hence priority 26.
    """

    def run(self, lines):
        text = "\n".join(lines)

        def _replace(m: re.Match) -> str:
            lang = (m.group(1) or "").strip().lower()
            content = m.group(2).rstrip("\n")
            highlighted = _highlight_code(content, lang)
            label = _html.escape(lang) if lang else "text"
            block_html = (
                '<div class="code-block">\n'
                '<div class="code-header">'
                f'<span class="code-lang">{label}</span>'
                '<button class="code-copy-btn" type="button">Copy</button>'
                "</div>\n"
                f"{highlighted}"
                "</div>"
            )
            placeholder = self.md.htmlStash.store(block_html)
            return f"\n\n{placeholder}\n\n"

        text = _CODE_BLOCK_RE.sub(_replace, text)
        return text.split("\n")


class _MermaidExtension(Extension):
    def extendMarkdown(self, md):
        md.preprocessors.register(
            _MermaidPreprocessor(md), "ulblog_mermaid", priority=27
        )


class _FencedCodeExtension(Extension):
    def extendMarkdown(self, md):
        md.preprocessors.register(
            _FencedCodePreprocessor(md), "ulblog_fenced_code", priority=26
        )


def render_markdown_to_html(
    content: str,
    title: str | None = None,
    header_html: str = "",
    head_html: str = "",
) -> str:
    """
    Render a markdown string into a complete HTML document.

    :param content: blog markdown content, with or without YAML frontmatter.
    :param title: optional. If omitted, use the text of the first H1, or a
        default value if there is none.
    :param header_html: HTML inserted right after the first ``</h1>`` (the
        generated page header, see :func:`.page.render_page_header_html`).
        Without an H1 it goes at the top of the body.
    :param head_html: extra tags appended to ``<head>``.
    :return: a standalone HTML string that opens directly in a browser.
    """
    body_md = _insert_toc_marker(strip_frontmatter(content))

    md = markdown.Markdown(
        extensions=[
            "tables",
            "toc",
            _MermaidExtension(),
            _FencedCodeExtension(),
        ],
        extension_configs={
            "toc": {
                "toc_depth": "2-2",
                "title": "目录",
                "slugify": slugify_unicode,
            },
        },
        output_format="html5",
    )

    body_html = md.convert(body_md)
    if header_html:
        idx = body_html.find("</h1>")
        if idx < 0:
            body_html = header_html + body_html
        else:
            idx += len("</h1>")
            body_html = body_html[:idx] + "\n" + header_html + body_html[idx:]

    if title is None:
        m = _H1_RE.search(body_md)
        title = m.group(1).strip() if m else _DEFAULT_TITLE

    # mermaid.js is about 3.5 MB: only pages that draw a diagram load it.
    mermaid_script = ""
    if '<pre class="mermaid">' in body_html:
        mermaid_script = (
            f'<script src="{_MERMAID_SRC}"></script>\n'
            "<script>mermaid.initialize({ startOnLoad: true });</script>\n"
        )

    pygments_css = HtmlFormatter(style="default").get_style_defs(".codehilite")
    title_safe = _html.escape(title)

    return (
        "<!DOCTYPE html>\n"
        '<html lang="zh-CN">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta name="robots" content="{ROBOTS_META_CONTENT}">\n'
        f'<meta name="referrer" content="{REFERRER_META_CONTENT}">\n'
        f"<title>{title_safe}</title>\n"
        f"{head_html}"
        "<style>\n"
        f"{_BASE_CSS}\n"
        f"{pygments_css}\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        f"{body_html}\n"
        f"{mermaid_script}"
        "<script>\n"
        f"{_COPY_JS}"
        "</script>\n"
        "</body>\n"
        "</html>\n"
    )

# -*- coding: utf-8 -*-

"""
Markdown -> HTML 渲染管线.

输入: 一篇博客的 markdown 文本 (含 YAML frontmatter).
输出: 一份独立的 HTML 文档.

设计要点:

- YAML frontmatter (文件最顶部 ``---`` 包裹的块) 在渲染前被剥离.
- TOC 自动生成, **仅含 H2 标题**, 放在 H1 + metadata blockquote 之后.
- ``` ```python / ```bash ``` 等带语言标签的 fenced code block 由我们自写的
  preprocessor 接管: 走 Pygments 做服务端语法高亮, 行号 (``linenos=table``),
  并在代码块上方加一条 header bar, 含语言名 + Copy 按钮.
- ``` ```mermaid ``` block 保留原文本, 包成 ``<pre class="mermaid">``,
  由浏览器端 mermaid.js (CDN 加载) 渲染.

外部依赖: ``markdown`` + ``pygments``.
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


_FRONTMATTER_RE = re.compile(r"\A---\s*\n.*?\n---\s*\n?", re.DOTALL)

# 仅匹配 ```mermaid 块, 由专用 preprocessor 处理.
_MERMAID_BLOCK_RE = re.compile(
    r"^```mermaid[ \t]*\n(.*?)^```[ \t]*$",
    re.DOTALL | re.MULTILINE,
)

# 匹配所有其他 ``` 围栏代码块. lang 允许字母 / 数字 / + / -.
# (mermaid 块已经被先一步的 _MermaidPreprocessor stash 走, 这里不会再撞.)
_CODE_BLOCK_RE = re.compile(
    r"^```([\w+\-]*)[ \t]*\n(.*?)^```[ \t]*$",
    re.DOTALL | re.MULTILINE,
)

_H1_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_H1_LINE_RE = re.compile(r"^#\s+\S")

# 钉在大版本上, 让 patch 和 minor 自动跟进, 但不会在某天被 major 悄悄换掉.
#
# **为什么是 11 而不是 10:** 作者写图用的 mermaid-styles skill 以 v11.3 的
# ``@{ shape: ... }`` 节点语法为主形式 (v11.3 以下才退回 ``([...])`` 这类
# 旧写法). 渲染器停在 10 会让按规范写出来的图直接报 Syntax error.
#
# 换大版本之前先跑一次全量回归: 把 ``blogs/`` 下所有 ```mermaid 块抽出来,
# 在目标版本里逐个 ``parse`` 加 ``render``, 确认没有存量图被新版本判死。
_MERMAID_CDN = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs"

_DEFAULT_TITLE = "Ubdemo Blog"

#: 每个页面 ``<head>`` 里的 robots 指令. 页面靠不可推测的 URL 分享, 不希望被
#: 搜索引擎收录, 也不希望爬虫顺着页面里的链接继续抓取.
ROBOTS_META_CONTENT = "noindex,nofollow"

#: 每个页面 ``<head>`` 里的 referrer 策略. 页面从 CDN 加载 mermaid.js, 读者也
#: 会点开正文里的外链; ``no-referrer`` 保证页面 URL (含 blog_id) 不会通过
#: ``Referer`` 头出现在第三方的日志里.
REFERRER_META_CONTENT = "no-referrer"

# CSS 和 JS 从外部文件加载, 避免 Python 源码里嵌入大段前端资源.
# 文件位于本包的 static/ 目录, 通过 pyproject.toml package-data 打包.
_STATIC_PKG = importlib.resources.files(__package__).joinpath("static")
_BASE_CSS = _STATIC_PKG.joinpath("blog.css").read_text(encoding="utf-8")
_COPY_JS = _STATIC_PKG.joinpath("copy.js").read_text(encoding="utf-8")


def strip_frontmatter(content: str) -> str:
    """剥离文件最顶部的 YAML frontmatter (``---`` 包裹) 并返回剩余正文."""
    return _FRONTMATTER_RE.sub("", content, count=1)


def _insert_toc_marker(md_text: str) -> str:
    """
    在 博客标准结构的 metadata blockquote 之后插入 ``[TOC]`` 占位符.
    Python-Markdown 的 ``toc`` 扩展会把 ``[TOC]`` 原地替换为渲染后的 TOC,
    所以 TOC 的位置由这里决定, 不再钉在文档顶部.

    判定规则:

    1. 找文档第一个 H1.
    2. 如果 H1 之后 (允许中间有空行) 紧跟一个 blockquote, 视其为 metadata
       blockquote, 在它之后插入 ``[TOC]``.
    3. 否则在 H1 之后直接插入 ``[TOC]``.
    4. 找不到 H1 则插在文档最开头.

    出现意外结构时位置会前移, 但 TOC 一定会出现, 不会丢失.
    """
    lines = md_text.split("\n")
    n = len(lines)

    h1_idx = -1
    for i, ln in enumerate(lines):
        if _H1_LINE_RE.match(ln):
            h1_idx = i
            break

    if h1_idx < 0:
        return "[TOC]\n\n" + md_text

    j = h1_idx + 1
    while j < n and lines[j].strip() == "":
        j += 1

    if j < n and lines[j].lstrip().startswith(">"):
        k = j
        while k < n and lines[k].lstrip().startswith(">"):
            k += 1
        insert_at = k
    else:
        insert_at = h1_idx + 1

    new_lines = lines[:insert_at] + ["", "[TOC]", ""] + lines[insert_at:]
    return "\n".join(new_lines)


def _highlight_code(code: str, lang: str) -> str:
    """用 Pygments 把 ``code`` 渲染成带行号的 HTML 片段."""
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
    把 ```mermaid 块替换为 raw HTML 占位符, 避免被后续 fenced code 处理.
    占位符走 ``md.htmlStash``, 在整个 Markdown pipeline 结束前不会被解析,
    最后才被替换回真实 HTML.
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
    接管 ``` ``` 围栏代码块. 调用 Pygments 高亮 (含行号), 外层套
    header bar (语言名 + Copy 按钮). 整段塞进 ``md.htmlStash``.

    必须在 ``_MermaidPreprocessor`` (priority 27) 之后, 在 Python-Markdown
    内置的 ``fenced_code`` (priority 25) 之前运行, 即 priority 26.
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
            _MermaidPreprocessor(md), "ubdemo_mermaid", priority=27
        )


class _FencedCodeExtension(Extension):
    def extendMarkdown(self, md):
        md.preprocessors.register(
            _FencedCodePreprocessor(md), "ubdemo_fenced_code", priority=26
        )


def render_markdown_to_html(
    content: str,
    title: str | None = None,
) -> str:
    """
    把 markdown 字符串渲染成完整的 HTML 文档.

    :param content: 博客 markdown 内容 (可含, 也可不含 YAML frontmatter).
    :param title: 可选. 不指定则尝试用文档第一个 H1 文本; 再不行用一个默认值.
    :return: 独立可在浏览器直接打开的 HTML 字符串.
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

    if title is None:
        m = _H1_RE.search(body_md)
        title = m.group(1).strip() if m else _DEFAULT_TITLE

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
        "<style>\n"
        f"{_BASE_CSS}\n"
        f"{pygments_css}\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        f"{body_html}\n"
        '<script type="module">\n'
        f"import mermaid from '{_MERMAID_CDN}';\n"
        "mermaid.initialize({ startOnLoad: true });\n"
        "</script>\n"
        "<script>\n"
        f"{_COPY_JS}"
        "</script>\n"
        "</body>\n"
        "</html>\n"
    )

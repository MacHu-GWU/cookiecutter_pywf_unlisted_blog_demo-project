# -*- coding: utf-8 -*-

"""
``cookiecutter_pywf_unlisted_blog_demo.renderer`` 的单元测试.

最后一个测试会把 ``tests/sample_blog.md`` 渲染成
``tests/sample_blog_output.html`` (放在 .gitignore 里), 用浏览器打开能直观
看到 TOC, 代码高亮, mermaid 图等所有 feature.
"""

from cookiecutter_pywf_unlisted_blog_demo.renderer import REFERRER_META_CONTENT
from cookiecutter_pywf_unlisted_blog_demo.renderer import ROBOTS_META_CONTENT
from cookiecutter_pywf_unlisted_blog_demo.renderer import render_markdown_to_html
from cookiecutter_pywf_unlisted_blog_demo.renderer import strip_frontmatter
from cookiecutter_pywf_unlisted_blog_demo.constants import MERMAID_VENDOR_PATH

import re
from pathlib import Path


_TESTS_DIR = Path(__file__).parent
SAMPLE_MD = _TESTS_DIR / "sample_blog.md"
SAMPLE_OUTPUT_HTML = _TESTS_DIR / "sample_blog_output.html"


# ---------- strip_frontmatter ----------


def test_strip_frontmatter_present():
    content = "---\nblog_id: abc\nfoo: bar\n---\n\n# Title\n\nbody\n"
    out = strip_frontmatter(content)
    assert "blog_id" not in out
    assert "foo: bar" not in out
    assert "# Title" in out


def test_strip_frontmatter_absent():
    content = "# Title\n\nbody\n"
    assert strip_frontmatter(content) == content


def test_strip_frontmatter_only_strips_leading_block():
    """正文中段出现的 ``---`` (例如水平线) 不能被误伤."""
    content = "# Title\n\nbody\n\n---\n\nmore body\n"
    out = strip_frontmatter(content)
    assert out == content


# ---------- render_markdown_to_html ----------


def test_render_minimal():
    html = render_markdown_to_html("# Hello\n\nWorld.\n")
    assert "<!DOCTYPE html>" in html
    assert "<title>Hello</title>" in html
    assert re.search(r"<h1[^>]*>Hello</h1>", html)
    assert "World." in html


def test_render_noindex_and_no_referrer():
    """每个页面都告诉搜索引擎不要收录, 也不把自己的 URL 通过 Referer 头带出去."""
    assert ROBOTS_META_CONTENT == "noindex,nofollow"
    assert REFERRER_META_CONTENT == "no-referrer"
    html = render_markdown_to_html("# Hello\n\nWorld.\n")
    head = html.split("</head>")[0]
    assert '<meta name="robots" content="noindex,nofollow">' in head
    assert '<meta name="referrer" content="no-referrer">' in head


def test_render_strips_frontmatter():
    md = "---\nblog_id: abc\nsecret: oops\n---\n\n# Hi\n\nBody.\n"
    html = render_markdown_to_html(md)
    assert "blog_id: abc" not in html
    assert "secret: oops" not in html


def test_render_explicit_title():
    html = render_markdown_to_html("# Auto Title\n\nx\n", title="Custom Title")
    assert "<title>Custom Title</title>" in html
    # H1 文本继续走正文渲染, 不被 title 替换.
    assert "Auto Title" in html


def test_render_default_title_when_no_h1():
    html = render_markdown_to_html("Just a paragraph.\n")
    assert "<title>Ubdemo Blog</title>" in html


def test_render_title_html_escaped():
    """H1 里的特殊字符在 <title> 中要被转义, 防 HTML injection."""
    html = render_markdown_to_html("# A & B <c>\n\nx\n")
    assert "<title>A &amp; B &lt;c&gt;</title>" in html


def test_render_toc_only_h2():
    """TOC 只能含 H2, 不能含 H1 / H3 / H4."""
    md = (
        "# H1 Title\n\n"
        "## Section Alpha\n\n"
        "### Subsection alpha-1\n\n"
        "#### Sub-sub alpha-1-a\n\n"
        "## Section Beta\n\n"
        "### Subsection beta-1\n\n"
    )
    html = render_markdown_to_html(md)
    toc_match = re.search(r'<div class="toc">(.*?)</div>', html, flags=re.DOTALL)
    assert toc_match, "expected a <div class='toc'> block"
    toc = toc_match.group(1)
    assert "Section Alpha" in toc
    assert "Section Beta" in toc
    assert "H1 Title" not in toc
    assert "Subsection alpha-1" not in toc
    assert "Sub-sub alpha-1-a" not in toc


def test_render_codehilite_applied():
    md = "```python\nx = 1\n```\n"
    html = render_markdown_to_html(md)
    # 外层 wrapper, 语言名, copy 按钮, 行号 table, codehilite class 全部到位.
    assert '<div class="code-block">' in html
    assert '<span class="code-lang">python</span>' in html
    assert '<button class="code-copy-btn" type="button">Copy</button>' in html
    assert "codehilitetable" in html  # linenos="table" 生成的表格
    assert 'class="codehilite"' in html
    assert "code-copy-btn" in html  # 也存在于 JS 里, 双保险


def test_render_code_block_unknown_lang_falls_back_to_text():
    """语言名不被 Pygments 识别时, 不抛错, lang label 仍是给定的名字."""
    md = "```nosuchlang\nhello\n```\n"
    html = render_markdown_to_html(md)
    assert '<span class="code-lang">nosuchlang</span>' in html
    assert "hello" in html


def test_render_code_block_no_lang_label_is_text():
    """没指定语言时, label 退化为 'text'."""
    md = "```\njust some text\n```\n"
    html = render_markdown_to_html(md)
    assert '<span class="code-lang">text</span>' in html
    assert "just some text" in html


def test_render_copy_js_injected_once():
    """copy 按钮的 click handler JS 应注入到文档底部, 而且只注入一次."""
    md = "```python\nx = 1\n```\n\n```bash\necho hi\n```\n"
    html = render_markdown_to_html(md)
    assert "navigator.clipboard" in html
    assert "code-copy-btn" in html
    # JS 的 IIFE 起手只出现一次, 即使有多个 code block.
    assert html.count("function copyText(text, btn)") == 1


def test_render_lang_label_escaped():
    """lang 字符串里的特殊字符在显示时被 HTML 转义."""
    # 这种 lang 实际不会有合法 lexer, 但本质是验证 escape 路径.
    md = "```c++\nint main() { return 0; }\n```\n"
    html = render_markdown_to_html(md)
    assert '<span class="code-lang">c++</span>' in html


def test_mermaid_script_only_on_pages_with_a_diagram():
    """mermaid.js is about 3.5 MB: a page without a diagram must not load it."""
    assert MERMAID_VENDOR_PATH not in render_markdown_to_html("# T\n\nText.\n")
    html = render_markdown_to_html("# T\n\n```mermaid\ngraph TD\n  A --> B\n```\n")
    # The shared vendored copy, relative to the page: no CDN, no domain.
    assert f'<script src="../{MERMAID_VENDOR_PATH}"></script>' in html
    assert "cdn.jsdelivr.net" not in html


def test_render_mermaid_passthrough():
    """```mermaid``` 块必须渲染成 <pre class='mermaid'>, 而不是 codehilite."""
    md = "```mermaid\ngraph TD\n  A --> B\n```\n"
    html = render_markdown_to_html(md)
    assert 'class="mermaid"' in html
    assert "graph TD" in html
    assert "A --&gt; B" in html  # mermaid 源文本被 HTML 转义
    # 不能掉到 codehilite 那条路.
    assert "language-mermaid" not in html
    assert MERMAID_VENDOR_PATH in html


def test_render_table():
    md = "| A | B |\n|---|---|\n| 1 | 2 |\n"
    html = render_markdown_to_html(md)
    assert "<table>" in html
    assert "<th>A</th>" in html
    assert "<td>1</td>" in html


def test_render_internal_link_resolves_to_heading_id():
    """[text](#anchor) 应该匹配到 H2 的 id (slugify_unicode 处理过)."""
    md = "## 章节一\n\n跳到 [章节二](#章节二)\n\n## 章节二\n\n内容.\n"
    html = render_markdown_to_html(md)
    # 链接保留为 #章节二
    assert 'href="#章节二"' in html
    # 对应 H2 的 id 也是 章节二
    assert re.search(r'<h2[^>]*id="章节二"', html)


# ---------- header_html / head_html ----------


def test_render_header_html_after_first_h1():
    """The generated page header goes right after the first ``</h1>``, before the TOC."""
    header = '<header class="ub-page-header">HEADER</header>\n'
    md = "# Title\n\nIntro.\n\n## Section\n\nBody.\n\n# Second H1\n"
    html = render_markdown_to_html(md, header_html=header)
    assert html.count("HEADER") == 1
    first_h1_end = html.find("</h1>")
    assert html.find("</h1>\n" + header) == first_h1_end
    assert html.find("HEADER") < html.find("Intro.") < html.find("Second H1")
    assert html.find("HEADER") < html.find('<div class="toc">')


def test_render_header_html_without_h1():
    """Without an H1 the header goes at the top of the body."""
    header = "<header>HEADER</header>\n"
    html = render_markdown_to_html("Just a paragraph.\n", header_html=header)
    body = html.split("<body>\n", 1)[1]
    assert body.startswith(header)


def test_render_without_header_html():
    html = render_markdown_to_html("# Title\n\nx\n")
    # The CSS names the class, but no header element is emitted.
    assert "<header" not in html


def test_render_head_html_in_head():
    tag = '<link rel="alternate" type="text/markdown" href="index.md">\n'
    html = render_markdown_to_html("# Title\n\nx\n", head_html=tag)
    head, body = html.split("</head>", 1)
    assert tag in head
    assert "text/markdown" not in body
    # After the title, before the style block.
    assert head.find("<title>") < head.find(tag) < head.find("<style>")


# ---------- 集成: 渲染样例博客并写出 HTML 供人工目检 ----------


def test_render_sample_blog_writes_output_html():
    md_content = SAMPLE_MD.read_text(encoding="utf-8")
    html = render_markdown_to_html(md_content)
    SAMPLE_OUTPUT_HTML.write_text(html, encoding="utf-8")

    # frontmatter 已剥离
    assert "blog_id: SampleBlog" not in html
    assert "demo:" not in html

    # 基础骨架
    assert "<!DOCTYPE html>" in html
    assert "<title>渲染管线 Feature 演示</title>" in html

    # TOC 只列 H2
    toc_match = re.search(r'<div class="toc">(.*?)</div>', html, flags=re.DOTALL)
    assert toc_match
    toc = toc_match.group(1)
    for h2 in (
        "一、文本与基础结构",
        "二、列表与引用",
        "三、内部链接与图片",
        "四、代码块和表格",
        "五、Mermaid 图",
        "六、结语",
    ):
        assert h2 in toc, f"H2 {h2!r} should be in TOC"
    # 这些是 H3/H4, 不应出现在 TOC 里
    assert "三级标题" not in toc
    assert "四级标题" not in toc

    # H1-H4 都渲染了
    assert re.search(r"<h1[^>]*>渲染管线 Feature 演示</h1>", html)
    assert re.search(r"<h2[^>]*>.*?一、文本与基础结构", html)
    assert re.search(r"<h3[^>]*>", html)
    assert re.search(r"<h4[^>]*>", html)

    # The TOC sits right after the H1: before the opening quote of the body
    # and before the first H2.
    pos_h1 = html.find("<h1")
    pos_toc = html.find('<div class="toc">')
    pos_first_bq = html.find("<blockquote>")
    pos_first_h2 = html.find("<h2")
    assert -1 < pos_h1 < pos_toc < pos_first_bq < pos_first_h2, (
        f"TOC position wrong: h1={pos_h1}, toc={pos_toc}, "
        f"first_blockquote={pos_first_bq}, first_h2={pos_first_h2}"
    )

    # 代码块: Python + Bash 都被 codehilite 处理 (各自一个 .code-block 外壳)
    assert html.count('<div class="code-block">') == 2
    # 语言标签
    assert '<span class="code-lang">python</span>' in html
    assert '<span class="code-lang">bash</span>' in html
    # 每个代码块都有自己的 Copy 按钮
    assert html.count('class="code-copy-btn"') == 2
    # 行号开了 (table-based linenos): 每个 code block 一个 <table>.
    # 不能直接 count("codehilitetable") 因为 Pygments 给的 CSS 里也含这个类名.
    assert html.count('<table class="codehilitetable">') == 2
    # bash 块里 token 化后的 'mise' / 'inst' 都应出现在 HTML 里
    # (Pygments 会在 word 之间插 <span class="w"> </span>, 所以不能整段匹配)
    assert "mise" in html
    assert "inst" in html

    # 表格
    assert "<table>" in html
    assert "<th>列 A</th>" in html

    # 列表
    assert "<ul>" in html
    assert "<ol>" in html

    # 引用
    assert "<blockquote>" in html

    # 图片相对引用保留
    assert 'src="sample_image.svg"' in html

    # mermaid 作为客户端块
    assert 'class="mermaid"' in html
    assert "graph TD" in html
    assert "language-mermaid" not in html
    assert MERMAID_VENDOR_PATH in html

    # 内部 # 链接 (TOC 自动生成的 + markdown 里手写的)
    assert 'href="#一文本与基础结构"' in html
    assert 'href="#四代码块和表格"' in html


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.renderer",
        preview=False,
    )

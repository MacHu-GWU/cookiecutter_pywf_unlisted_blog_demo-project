# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m53_page`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m53_page import make_page_spec
from cookiecutter_pywf_unlisted_blog_demo.m53_page import PageSpec
from cookiecutter_pywf_unlisted_blog_demo.m53_page import render_head_html
from cookiecutter_pywf_unlisted_blog_demo.m53_page import render_page_header_html
from cookiecutter_pywf_unlisted_blog_demo.m53_page import render_share_text

from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_BADGE
from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_BLOG_LABEL
from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_LINK_TEXT
from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_SUBGROUP_LABEL
from cookiecutter_pywf_unlisted_blog_demo.m11_models import PageKindEnum
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_subgroup
import html
import pickle


BLOG_ID = "Hq7RtYp3MxVb9KcW"

PAGE_URL = f"https://blogs.example.com/blogs/{BLOG_ID}/index.html"

MD_URL = f"https://blogs.example.com/blogs/{BLOG_ID}/index.md"

AI_URL = "https://tools.example.com/fallback#q=a%20b&x=1"


def _spec(**kwargs) -> PageSpec:
    params = dict(
        kind=PageKindEnum.blog,
        blog_id=BLOG_ID,
        page_url=PAGE_URL,
        md_url=MD_URL,
        ai_reader_url=AI_URL,
    )
    params.update(kwargs)
    return PageSpec(**params)


def test_page_kind_enum():
    assert PageKindEnum.blog.value == "blog"
    assert PageKindEnum.subgroup.value == "subgroup"


def test_page_spec_is_picklable():
    """The builder sends specs to worker processes."""
    spec = _spec(description="d", author="a")
    assert pickle.loads(pickle.dumps(spec)) == spec


def _full_spec(**kwargs) -> PageSpec:
    params = dict(
        title="Post Title",
        description="What this post covers",
        author="Jordan",
        created_at="2026-01-01",
        updated_at="2026-02-02",
    )
    params.update(kwargs)
    return _spec(**params)


def test_render_page_header_html_full_blog():
    out = render_page_header_html(_full_spec())
    assert out.startswith('<header class="ub-page-header">\n')
    assert out.endswith("</header>\n")
    # One widget: the info rows, then the buttons.
    assert out.count('<ul class="ub-info">') == 1
    assert out.index('<ul class="ub-info">') < out.index("ub-chips")
    rows = [
        '<li><span class="ub-key">主题</span><span class="ub-val">What this post covers</span></li>',
        '<li><span class="ub-key">作者</span><span class="ub-val">Jordan</span></li>',
        '<li><span class="ub-key">发布于</span><span class="ub-val">2026-01-01</span></li>',
        '<li><span class="ub-key">更新于</span><span class="ub-val">2026-02-02</span></li>',
        f'<li><span class="ub-key">本文链接</span><span class="ub-val"><a href="{PAGE_URL}">{PAGE_URL}</a></span></li>',
    ]
    positions = [out.index(row) for row in rows]
    assert positions == sorted(positions)
    # The AI reader is the last row.
    assert positions[-1] < out.index('<li class="ub-ai-reader">') < out.index("</ul>")
    assert f'<span class="ub-key ub-ai-badge">{AI_READER_BADGE}</span>' in out
    assert AI_READER_BADGE == "📖🤖 AI 伴读"
    assert AI_READER_BLOG_LABEL in out
    assert AI_READER_SUBGROUP_LABEL not in out
    assert AI_READER_LINK_TEXT in out
    assert 'href="https://tools.example.com/fallback#q=a%20b&amp;x=1"' in out
    assert 'target="_blank" rel="noopener noreferrer"' in out
    # Chip buttons carry the values to copy.
    assert f'data-copy="{BLOG_ID}"' in out
    assert f"ID <code>{BLOG_ID}</code>" in out
    assert f'data-copy="{PAGE_URL}"' in out
    assert f'data-copy="{MD_URL}"' in out
    assert f'data-copy="{html.escape(render_share_text(_full_spec()))}"' in out
    assert out.count('data-copied="Copied"') == 4
    assert (
        out.index("Copy link")
        < out.index("Copy raw link")
        < out.index("Copy share text")
        < out.index("raw ↗")
    )
    assert (
        '<a class="ub-chip" href="index.md" title="Open the raw markdown">raw ↗</a>'
        in out
    )


def test_render_page_header_html_subgroup_labels():
    out = render_page_header_html(_spec(kind=PageKindEnum.subgroup))
    assert AI_READER_SUBGROUP_LABEL in out
    assert AI_READER_BLOG_LABEL not in out
    assert '<span class="ub-key">本系列链接</span>' in out
    assert "本文链接" not in out


def test_render_page_header_html_minimal():
    """Empty fields (not VALID front matter) drop their rows; link and AI reader stay."""
    out = render_page_header_html(_spec())
    for label in ("主题", "作者", "发布于", "更新于"):
        assert f'<span class="ub-key">{label}</span>' not in out
    assert '<span class="ub-key">本文链接</span>' in out
    assert '<li class="ub-ai-reader">' in out
    assert "ub-chips" in out


def test_render_page_header_html_escapes_user_text():
    spec = _spec(
        title="<T>",
        description='<script>alert("x")</script>',
        author="A & <B>",
        created_at="<d>",
        updated_at="<u>",
        blog_id='"><b>',
        page_url='https://x.example.com/"onmouseover="',
    )
    out = render_page_header_html(spec)
    assert "<script>" not in out
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in out
    assert '<span class="ub-val">A &amp; &lt;B&gt;</span>' in out
    assert '<span class="ub-val">&lt;d&gt;</span>' in out
    assert '<span class="ub-val">&lt;u&gt;</span>' in out
    assert "<b>" not in out
    assert "<T>" not in out
    assert 'data-copy="&quot;&gt;&lt;b&gt;"' in out
    assert "ID <code>&quot;&gt;&lt;b&gt;</code>" in out
    assert '"onmouseover="' not in out


def test_render_share_text_full_blog():
    assert render_share_text(_full_spec()) == (
        "# Post Title\n"
        "\n"
        "- 主题: What this post covers\n"
        "- 作者: Jordan\n"
        "- 发布于: 2026-01-01\n"
        "- 更新于: 2026-02-02\n"
        f"- 本文链接: {PAGE_URL}\n"
    )
    assert AI_URL not in render_share_text(_full_spec())


def test_render_share_text_minimal_subgroup():
    """No title, no front matter values: only the link row remains."""
    out = render_share_text(_spec(kind=PageKindEnum.subgroup))
    assert out == f"- 本系列链接: {PAGE_URL}\n"


def test_render_head_html():
    out = render_head_html(_spec(description='A & "B"'))
    assert '<link rel="alternate" type="text/markdown" href="index.md">' in out
    assert '<meta name="description" content="A &amp; &quot;B&quot;">' in out
    assert out.endswith("\n")


def test_render_head_html_without_description():
    out = render_head_html(_spec())
    assert '<link rel="alternate" type="text/markdown" href="index.md">' in out
    assert 'name="description"' not in out
    assert 'property="og:description"' not in out


def test_render_head_html_open_graph():
    spec = _spec(title='T & "U"', description="D")
    out = render_head_html(spec)
    assert '<meta property="og:title" content="T &amp; &quot;U&quot;">' in out
    assert '<meta property="og:description" content="D">' in out
    assert '<meta property="og:type" content="article">' in out
    assert f'<meta property="og:url" content="{spec.page_url}">' in out
    # og:url is the page itself: it names no other page.
    assert out.count("https://") == 1


def test_make_page_spec():
    meta = parse_blog(
        "---\nblog_id: AAAAAAAAAAAAAAAA\ndescription: d\nauthor: A\n"
        "created_at: 2026-01-02\n---\n\n# T\n\nBody.\n"
    )
    spec = make_page_spec(
        PageKindEnum.blog,
        "AAAAAAAAAAAAAAAA",
        meta.metadata,
        meta.prop.h1,
        domain="d.com",
        prefix="p",
    )
    assert spec.page_url == "https://d.com/p/AAAAAAAAAAAAAAAA/index.html"
    assert spec.md_url == "https://d.com/p/AAAAAAAAAAAAAAAA/index.md"
    assert (spec.title, spec.author, spec.created_at, spec.updated_at) == (
        "T",
        "A",
        "2026-01-02",
        "",
    )
    assert spec.toc is None
    sg = make_page_spec(
        PageKindEnum.subgroup,
        "BBBBBBBBBBBBBBBB",
        parse_subgroup("# S\n").metadata,
        parse_subgroup("# S\n").prop.h1,
        domain="d.com",
        prefix="p",
        articles=[],
        toc=[],
    )
    assert sg.author == "" and sg.toc == []


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m53_page",
        preview=False,
    )

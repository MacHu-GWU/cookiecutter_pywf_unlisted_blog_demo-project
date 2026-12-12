# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.search_page import SEARCH_KIND_BLOG
from cookiecutter_pywf_unlisted_blog_demo.search_page import SEARCH_KIND_SUBGROUP
from cookiecutter_pywf_unlisted_blog_demo.search_page import SEARCH_SLUG_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.search_page import collect_search_entries
from cookiecutter_pywf_unlisted_blog_demo.search_page import is_valid_search_slug
from cookiecutter_pywf_unlisted_blog_demo.search_page import markdown_to_search_text
from cookiecutter_pywf_unlisted_blog_demo.search_page import render_search_page
from cookiecutter_pywf_unlisted_blog_demo.search_page import write_search_page

import json
import re

import pytest

from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.init import init_blog
from cookiecutter_pywf_unlisted_blog_demo.init import init_group
from cookiecutter_pywf_unlisted_blog_demo.init import init_subgroup
from cookiecutter_pywf_unlisted_blog_demo.local_link import format_local_link_line
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.utils import is_valid_blog_id
from cookiecutter_pywf_unlisted_blog_demo.utils import new_blog_id

DOMAIN = "ubdemo-blogs.example.com"
PREFIX = "ubdemo-prefix/blogs"
REPO = "https://github.com/owner/repo"
SLUG = new_blog_id(length=SEARCH_SLUG_LENGTH)


def _site(tmp_path):
    blogs = tmp_path / "blogs"
    init_group(blogs / "g", h1="G")
    sg = blogs / "g" / "my-series"
    init_subgroup(sg, h1="系列标题", description="系列简介")
    pub = init_blog(
        sg / "01-render-features", h1="渲染特性一览", author="A", description="d1"
    )
    with pub.open("a", encoding="utf-8") as f:
        f.write("\n正文提到 [Python](https://python.org) 和 `mermaid`.\n")
    draft = init_blog(sg / "02-draft", h1="草稿", author="A", description="d2")
    text = draft.read_text(encoding="utf-8")
    draft.write_text(text.replace("\n---\n", "\ndraft: true\n---\n", 1), "utf-8")
    init_blog(sg / "03-no-h1", h1="", author="A", description="d3")
    return blogs, pub


class TestSlug:
    def test_valid_slug(self):
        assert is_valid_search_slug(SLUG)
        # Stronger than a blog_id, and never mistaken for one.
        assert SEARCH_SLUG_LENGTH > BLOG_ID_LENGTH
        assert not is_valid_blog_id(SLUG)

    @pytest.mark.parametrize(
        "slug",
        ["", "short", SLUG[:-1], SLUG + "a", SLUG[:-1] + "0", SLUG[:-1] + "_"],
    )
    def test_invalid_slug(self, slug):
        assert not is_valid_search_slug(slug)


def test_markdown_to_search_text():
    content = (
        "---\nblog_id: x\n---\n\n# Title\n\n"
        + format_local_link_line("https://d/p/x/index.html")
        + "\n\n## Part *one*\n\n- item [link text](https://a.b) ![img](a.png)\n"
        "> quote <b>bold</b>\n\n```python\nprint(1)\n```\n\n`snake_case`\n"
    )
    text = markdown_to_search_text(content)
    assert text == "Title Part one item link text quote bold print(1) snake_case"


class TestCollect:
    def test_pages_and_fields(self, tmp_path):
        blogs, pub = _site(tmp_path)
        entries = collect_search_entries(
            blogs, domain=DOMAIN, prefix=PREFIX, github_repo_url=REPO + "/"
        )
        # Subgroup first, then its posts; no draft, no page without an H1.
        assert [e.kind for e in entries] == [SEARCH_KIND_SUBGROUP, SEARCH_KIND_BLOG]
        sg, post = entries
        assert sg.title == "系列标题"
        assert sg.description == "系列简介"
        assert sg.source_path == "blogs/g/my-series/README.md"
        assert sg.folders == "g / my-series"
        assert post.folders == "g / my-series / 01-render-features"
        blog_id = parse_blog(pub.read_text("utf-8")).metadata.blog_id.value
        assert post.blog_id == blog_id
        assert post.url == f"https://{DOMAIN}/{PREFIX}/{blog_id}/index.html"
        assert post.github_url == (
            f"{REPO}/blob/HEAD/blogs/g/my-series/01-render-features/README.md"
        )
        assert "正文提到 Python 和 mermaid." in post.body

    def test_no_repo_url_means_no_github_link(self, tmp_path):
        blogs, _ = _site(tmp_path)
        entries = collect_search_entries(blogs, domain=DOMAIN, prefix=PREFIX)
        assert all(e.github_url == "" for e in entries)


class TestRender:
    def test_page_is_private_and_self_contained(self, tmp_path):
        blogs, _ = _site(tmp_path)
        entries = collect_search_entries(blogs, domain=DOMAIN, prefix=PREFIX)
        page = render_search_page(entries)
        assert '<meta name="robots" content="noindex,nofollow">' in page
        assert '<meta name="referrer" content="no-referrer">' in page
        # Nothing loaded from anywhere: no external script, style or image.
        assert not re.search(r"<(script|link|img)[^>]+(src|href)=", page)
        match = re.search(
            r'<script id="ss-data" type="application/json">(.*?)</script>', page, re.S
        )
        data = json.loads(match.group(1))
        assert [d["blog_id"] for d in data] == [e.blog_id for e in entries]

    def test_embedded_json_cannot_close_the_script(self, tmp_path):
        blogs, pub = _site(tmp_path)
        with pub.open("a", encoding="utf-8") as f:
            f.write("\n`</script><script>alert(1)</script>`\n")
        entries = collect_search_entries(blogs, domain=DOMAIN, prefix=PREFIX)
        page = render_search_page(entries)
        assert "alert(1)</script>" not in page
        assert page.count("</script>") == 2  # the data block and the code

    def test_write(self, tmp_path):
        blogs, _ = _site(tmp_path)
        entries = collect_search_entries(blogs, domain=DOMAIN, prefix=PREFIX)
        path = write_search_page(tmp_path / "out", SLUG, entries)
        assert path == tmp_path / "out" / SLUG / "index.html"
        assert path.read_text("utf-8").startswith("<!DOCTYPE html>")

    def test_write_refuses_a_bad_slug_without_showing_it(self, tmp_path):
        with pytest.raises(ValueError) as e:
            write_search_page(tmp_path, "my-secret-but-bad-slug", [])
        assert "my-secret-but-bad-slug" not in str(e.value)
        assert not any(tmp_path.iterdir())


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.search_page",
        preview=False,
    )

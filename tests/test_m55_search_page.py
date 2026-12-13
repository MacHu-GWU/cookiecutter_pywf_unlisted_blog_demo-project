# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m55_search_page`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m55_search_page import collect_search_entries
from cookiecutter_pywf_unlisted_blog_demo.m55_search_page import render_search_page
from cookiecutter_pywf_unlisted_blog_demo.m55_search_page import write_search_page

from cookiecutter_pywf_unlisted_blog_demo.constants import SEARCH_KIND_BLOG
from cookiecutter_pywf_unlisted_blog_demo.constants import SEARCH_KIND_SUBGROUP
from cookiecutter_pywf_unlisted_blog_demo.constants import SEARCH_SLUG_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import new_blog_id
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_blog
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_group
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_subgroup
import dataclasses
import json
import re
import pytest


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


class TestCollect:
    def test_pages_and_fields(self, tmp_path):
        blogs, pub = _site(tmp_path)
        entries = collect_search_entries(
            blogs, domain=DOMAIN, prefix=PREFIX, github_repo_url=REPO + "/"
        )
        # Subgroup first, then its posts; no group, no draft, no page without an H1.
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
        # The body is not indexed: no field carries it.
        assert "正文提到" not in json.dumps(
            dataclasses.asdict(post), ensure_ascii=False
        )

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
        # Two kind filters, both on by default, and a kind column.
        assert 'data-kind="group"' not in page
        for kind, label in (("subgroup", "系列"), ("blog", "博文")):
            assert (
                f'<button type="button" class="ss-filter on" data-kind="{kind}" '
                f'aria-pressed="true">{label}</button>'
            ) in page
        assert "<th>路径</th><th>类型</th><th>标题</th><th>ID</th>" in page

    def test_embedded_json_cannot_close_the_script(self, tmp_path):
        blogs, _ = _site(tmp_path)
        entries = collect_search_entries(blogs, domain=DOMAIN, prefix=PREFIX)
        entries[0] = dataclasses.replace(
            entries[0], description="</script><script>alert(1)</script>"
        )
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
        "cookiecutter_pywf_unlisted_blog_demo.m55_search_page",
        preview=False,
    )

# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m52_toc`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m52_toc import build_toc_articles
from cookiecutter_pywf_unlisted_blog_demo.m52_toc import build_toc_links
from cookiecutter_pywf_unlisted_blog_demo.m52_toc import select_toc_blogs

from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.m31_scanner import Blog


VALID_ID_B1 = "ABCDEFGHJKMNPQRS"

VALID_ID_B2 = "TVWXYZ23456789ab"


def _blog_text(blog_id: str | None, h1: str | None = "Test Blog") -> str:
    """A Blog README.md in the front matter format; ``None`` drops blog_id / H1."""
    lines = ["---"]
    if blog_id is not None:
        lines.append(f"blog_id: {blog_id}")
    lines += [
        'description: "test"',
        'author: "UbdemoAuthor"',
        'created_at: "2026-05-01"',
        'updated_at: "2026-05-16"',
        "---",
        "",
    ]
    if h1 is not None:
        lines += [f"# {h1}", ""]
    lines += ["## Body", "", "Some content.", ""]
    return "\n".join(lines)


def _blog(path: str, text: str) -> Blog:
    return Blog(path=path, doc=parse_blog(text))


# ============================================================================
# select_toc_blogs
# ============================================================================


class TestSelectTocBlogs:
    def test_keeps_valid_in_folder_order(self):
        blogs = [
            _blog("/b/g/sg/01-a", _blog_text(VALID_ID_B1, h1="A")),
            _blog("/b/g/sg/02-b", _blog_text(VALID_ID_B2, h1="B")),
        ]
        assert select_toc_blogs(blogs) == blogs

    def test_skips_blog_without_valid_blog_id_or_h1(self):
        good = _blog("/b/g/sg/01-good", _blog_text(VALID_ID_B1, h1="Good"))
        blogs = [
            _blog("/b/g/sg/00-no-id", _blog_text(None, h1="No ID")),
            good,
            _blog("/b/g/sg/02-bad-id", _blog_text("not-a-valid-id", h1="Bad ID")),
            _blog("/b/g/sg/03-no-h1", _blog_text(VALID_ID_B2, h1=None)),
        ]
        assert select_toc_blogs(blogs) == [good]

    def test_other_fields_do_not_matter(self):
        """Only blog_id and H1 decide; a blog missing e.g. its author still counts."""
        text = _blog_text(VALID_ID_B1, h1="A").replace('author: "UbdemoAuthor"\n', "")
        blog = _blog("/b/g/sg/01-a", text)
        assert blog.doc.metadata.author.is_missing
        assert select_toc_blogs([blog]) == [blog]

    def test_empty(self):
        assert select_toc_blogs([]) == []


def test_toc_links_and_articles_share_one_selection():
    blogs = [
        _blog("/b/g/sg/01-a", _blog_text(VALID_ID_B1, h1="A")),
        _blog("/b/g/sg/02-no-id", _blog_text(None, h1="B")),
    ]
    links = build_toc_links(blogs, domain="d.com", prefix="p")
    articles = build_toc_articles(blogs, domain="d.com", prefix="p")
    assert [x.title for x in links] == [x.title for x in articles] == ["A"]
    assert links[0].url == f"https://d.com/p/{VALID_ID_B1}/index.html"
    assert articles[0].url == f"https://d.com/p/{VALID_ID_B1}/index.md"


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m52_toc",
        preview=False,
    )

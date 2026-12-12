# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m13_urls`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m13_urls import build_blog_md_url
from cookiecutter_pywf_unlisted_blog_demo.m13_urls import build_blog_url
from cookiecutter_pywf_unlisted_blog_demo.m13_urls import github_source_url
from cookiecutter_pywf_unlisted_blog_demo.m13_urls import key_to_url


def test_build_blog_url():
    blog_id = "xY8kP2mNqR4tWvZ7"
    domain = "ubdemo-blogs.example.com"
    prefix = "blogs"

    assert build_blog_url(blog_id, domain, prefix) == (
        "https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/index.html"
    )
    assert build_blog_url(blog_id, domain, prefix, with_index_html=False) == (
        "https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/"
    )
    assert build_blog_url(blog_id, "/" + domain + "/", "/" + prefix + "/") == (
        "https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/index.html"
    )


def test_build_blog_md_url():
    """The raw markdown sits next to ``index.html`` as ``index.md``."""
    blog_id = "xY8kP2mNqR4tWvZ7"
    domain = "ubdemo-blogs.example.com"
    expected = (
        "https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/xY8kP2mNqR4tWvZ7/index.md"
    )
    assert build_blog_md_url(blog_id, domain, "ubdemo-prefix/blogs") == expected
    assert (
        build_blog_md_url(blog_id, "/" + domain + "/", "/ubdemo-prefix/blogs/")
        == expected
    )
    # Same directory as the page.
    assert (
        build_blog_md_url(blog_id, domain, "blogs").rsplit("/", 1)[0]
        == (build_blog_url(blog_id, domain, "blogs").rsplit("/", 1)[0])
    )


def test_key_to_url():
    assert key_to_url("d.com/", "/p/x/index.html") == "https://d.com/p/x/index.html"


def test_github_source_url():
    assert github_source_url("", "blogs/a/README.md") == ""
    assert github_source_url("https://github.com/o/r/", "blogs/a/README.md") == (
        "https://github.com/o/r/blob/HEAD/blogs/a/README.md"
    )


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m13_urls",
        preview=False,
    )

# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m21_frontmatter`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m21_frontmatter import find_frontmatter_close
from cookiecutter_pywf_unlisted_blog_demo.m21_frontmatter import (
    FRONTMATTER_SEARCH_LIMIT,
)
from cookiecutter_pywf_unlisted_blog_demo.m21_frontmatter import strip_frontmatter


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


def test_find_frontmatter_close():
    assert find_frontmatter_close([]) is None
    assert find_frontmatter_close(["# T\n"]) is None
    assert find_frontmatter_close(["---\n", "a: 1\n", "---  \n", "x"]) == 2
    # No closing line within the limit.
    long_block = ["---"] + ["a: 1"] * FRONTMATTER_SEARCH_LIMIT + ["---"]
    assert find_frontmatter_close(long_block) is None
    assert find_frontmatter_close(long_block[:-2] + ["---"]) == FRONTMATTER_SEARCH_LIMIT


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m21_frontmatter",
        preview=False,
    )

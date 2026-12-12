# -*- coding: utf-8 -*-

"""
Tests for the pure helpers in ``cookiecutter_pywf_unlisted_blog_demo.utils``:
charset and length checks, random IDs, URL building, the asset copy rule.
"""

from cookiecutter_pywf_unlisted_blog_demo.utils import build_blog_url
from cookiecutter_pywf_unlisted_blog_demo.utils import build_blog_md_url
from cookiecutter_pywf_unlisted_blog_demo.utils import is_valid_blog_id
from cookiecutter_pywf_unlisted_blog_demo.utils import new_blog_id
from cookiecutter_pywf_unlisted_blog_demo.utils import is_copyable_asset

import pytest

from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_CHARSET
from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_LENGTH


def test_charset():
    assert len(BLOG_ID_CHARSET) == 57
    for ch in "01loO":
        assert ch not in BLOG_ID_CHARSET


def test_new_blog_id():
    blog_id = new_blog_id()
    assert len(blog_id) == BLOG_ID_LENGTH
    assert set(blog_id).issubset(set(BLOG_ID_CHARSET))
    assert new_blog_id() != new_blog_id()


def test_is_valid_blog_id():
    assert is_valid_blog_id(new_blog_id()) is True
    assert is_valid_blog_id("abc") is False
    assert is_valid_blog_id("0" * BLOG_ID_LENGTH) is False
    assert is_valid_blog_id("l" * BLOG_ID_LENGTH) is False
    assert is_valid_blog_id(12345) is False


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


class TestIsCopyableAsset:
    @pytest.mark.parametrize(
        "name, expected",
        [
            ("cover.png", True),
            ("Cover.PNG", True),
            ("diagram.svg", True),
            ("example.py", True),
            ("roadmap-viz.html", True),
            ("ROADMAP-VIZ.HTML", True),
            ("scratch.html", False),
            ("index.html", False),
            ("viz.html", False),  # the suffix marker needs a name before it
            ("notes.txt", False),
            (".DS_Store", False),
            ("README.md", False),  # index.md is written by the builder
            ("index.md", False),
            ("_plan.md", False),
            ("NOTES.MD", False),
        ],
    )
    def test_matrix(self, name, expected):
        assert is_copyable_asset(Path(name)) is expected


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.utils",
        preview=False,
    )

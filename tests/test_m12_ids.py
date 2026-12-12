# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m12_ids`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m12_ids import find_duplicates
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import hash_search_slug
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import INVALID_SEARCH_SLUG_MESSAGE
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import is_valid_blog_id
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import is_valid_search_slug
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import mask_search_slug
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import new_blog_id
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_CHARSET
from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.constants import SEARCH_SLUG_LENGTH
import pytest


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


SLUG = new_blog_id(length=SEARCH_SLUG_LENGTH)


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


def test_find_duplicates():
    a, b = Path("a/README.md"), Path("b/README.md")
    assert find_duplicates([("x", a), ("y", b)]) == {}
    assert find_duplicates([("x", a), ("y", b), ("x", b)]) == {"x": [a, b]}


def test_hash_and_mask_search_slug():
    slug = new_blog_id(length=SEARCH_SLUG_LENGTH)
    assert hash_search_slug("") == ""
    assert len(hash_search_slug(slug)) == 64
    assert (
        mask_search_slug(f"p/{slug}/index.html", slug) == "p/<search-page>/index.html"
    )
    assert mask_search_slug("text", "") == "text"


def test_invalid_search_slug_message_never_shows_a_slug():
    assert "ULBLOG_SEARCH_SLUG" in INVALID_SEARCH_SLUG_MESSAGE
    assert "new-search-slug" in INVALID_SEARCH_SLUG_MESSAGE


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m12_ids",
        preview=False,
    )

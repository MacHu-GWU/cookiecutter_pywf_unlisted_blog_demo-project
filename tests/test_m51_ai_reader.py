# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m51_ai_reader`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m51_ai_reader import build_blog_ai_reader_url
from cookiecutter_pywf_unlisted_blog_demo.m51_ai_reader import build_blog_prompt
from cookiecutter_pywf_unlisted_blog_demo.m51_ai_reader import build_deeplink
from cookiecutter_pywf_unlisted_blog_demo.m51_ai_reader import (
    build_subgroup_ai_reader_url,
)
from cookiecutter_pywf_unlisted_blog_demo.m51_ai_reader import build_subgroup_prompt

import pytest
from urllib.parse import unquote

from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_BASE_URL
from cookiecutter_pywf_unlisted_blog_demo.m11_models import Link


MD_URL_1 = "https://blogs.example.com/blogs/Hq7RtYp3MxVb9KcW/index.md"

MD_URL_2 = "https://blogs.example.com/blogs/Zp4WxN8kQrT2mVhD/index.md"


def _fragment(url: str) -> str:
    assert url.startswith(AI_READER_BASE_URL)
    return url[len(AI_READER_BASE_URL) :]


@pytest.mark.parametrize(
    "prompt,expected",
    [
        ("a b", "a%20b"),
        ("中", "%E4%B8%AD"),
        ("读", "%E8%AF%BB"),
        ("!~*'()", "!~*'()"),
        ("-_.", "-_."),
        ("AZaz09", "AZaz09"),
        ("/:?#", "%2F%3A%3F%23"),
        ("&=+", "%26%3D%2B"),
        ("%", "%25"),
        ("\n", "%0A"),
        ("[x](y)", "%5Bx%5D(y)"),
    ],
)
def test_build_deeplink_encoding(prompt, expected):
    """Matches JavaScript ``encodeURIComponent`` byte for byte."""
    assert build_deeplink(prompt) == AI_READER_BASE_URL + expected


def test_build_deeplink_round_trip():
    prompt = "请读 https://x.example.com/a?b=1#c (now!)\n第二行 ~ * '"
    url = build_deeplink(prompt)
    assert unquote(_fragment(url)) == prompt
    # The fragment carries no raw separator that would break the URL.
    for ch in " /:?#&\n":
        assert ch not in _fragment(url)


def test_build_blog_prompt():
    prompt = build_blog_prompt(MD_URL_1)
    assert MD_URL_1 in prompt
    assert "{md_url}" not in prompt
    assert "index.html" not in prompt


def test_build_subgroup_prompt():
    articles = [
        Link(title="First Post", url=MD_URL_1),
        Link(title="Second Post", url=MD_URL_2),
    ]
    prompt = build_subgroup_prompt(articles)
    first = f"- [First Post]({MD_URL_1})"
    second = f"- [Second Post]({MD_URL_2})"
    assert f"{first}\n{second}" in prompt
    assert prompt.index(first) < prompt.index(second)
    assert "{articles}" not in prompt


def test_build_blog_ai_reader_url():
    url = build_blog_ai_reader_url(MD_URL_1)
    assert url == build_deeplink(build_blog_prompt(MD_URL_1))
    assert unquote(_fragment(url)) == build_blog_prompt(MD_URL_1)


def test_build_subgroup_ai_reader_url():
    articles = [Link(title="Only Post", url=MD_URL_1)]
    url = build_subgroup_ai_reader_url(articles)
    assert url == build_deeplink(build_subgroup_prompt(articles))
    assert unquote(_fragment(url)) == build_subgroup_prompt(articles)


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m51_ai_reader",
        preview=False,
    )

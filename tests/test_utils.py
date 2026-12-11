# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.utils`` 的纯函数.

这个模块刻意保持简单 (只有 charset/长度校验 + 随机生成 + URL 拼接), 测试也简短.
跟文档结构理解 / 解析 / 渲染相关的逻辑都在 :mod:`.blog_md`, 见
``tests/test_blog_md.py``.
"""

from cookiecutter_pywf_unlisted_blog_demo.utils import build_blog_url
from cookiecutter_pywf_unlisted_blog_demo.utils import build_blog_md_url
from cookiecutter_pywf_unlisted_blog_demo.utils import is_valid_blog_id
from cookiecutter_pywf_unlisted_blog_demo.utils import new_blog_id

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


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.utils",
        preview=False,
    )

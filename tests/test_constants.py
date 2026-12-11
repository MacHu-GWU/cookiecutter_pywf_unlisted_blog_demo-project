# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_CHARSET
from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.constants import ALLOWED_PUBLIC_FILE_EXTS
from cookiecutter_pywf_unlisted_blog_demo.constants import COPYABLE_SOURCE_EXTS
from cookiecutter_pywf_unlisted_blog_demo.constants import EnvVarNameEnum

import math


def test_blog_id_charset_drops_confusable_characters():
    """57 个字符, 不含 0 / 1 / l / o / O, 且没有重复."""
    assert len(BLOG_ID_CHARSET) == 57
    assert len(set(BLOG_ID_CHARSET)) == 57
    for ch in "01loO":
        assert ch not in BLOG_ID_CHARSET


def test_blog_id_entropy_is_out_of_brute_force_range():
    """16 位 x 57 字符约 93 bits, 设计文档以 90 bits 作为下限."""
    bits = BLOG_ID_LENGTH * math.log2(len(BLOG_ID_CHARSET))
    assert bits > 90


def test_copyable_exts_exclude_html():
    """正文 index.html 由 builder 渲染, 源目录里只有 ``-viz.html`` 附页会被复制."""
    assert ".html" in ALLOWED_PUBLIC_FILE_EXTS
    assert ".html" not in COPYABLE_SOURCE_EXTS


def test_env_var_names_share_one_prefix():
    for member in EnvVarNameEnum:
        assert member.value.startswith("UBDEMO_R2_")


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.constants",
        preview=False,
    )

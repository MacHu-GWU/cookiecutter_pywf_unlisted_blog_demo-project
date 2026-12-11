# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_CHARSET
from cookiecutter_pywf_unlisted_blog_demo.constants import BLOG_ID_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.constants import ALLOWED_PUBLIC_FILE_EXTS
from cookiecutter_pywf_unlisted_blog_demo.constants import COPYABLE_SOURCE_EXTS
from cookiecutter_pywf_unlisted_blog_demo.constants import EnvVarNameEnum
from cookiecutter_pywf_unlisted_blog_demo.constants import RAW_MD_FILENAME
from cookiecutter_pywf_unlisted_blog_demo.constants import INDEX_HTML_FILENAME
from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_BASE_URL
from cookiecutter_pywf_unlisted_blog_demo.constants import (
    AI_READER_BLOG_PROMPT_TEMPLATE,
)
from cookiecutter_pywf_unlisted_blog_demo.constants import (
    AI_READER_SUBGROUP_PROMPT_TEMPLATE,
)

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


def test_raw_md_filename():
    """The raw markdown is ``index.md``, next to ``index.html``."""
    assert RAW_MD_FILENAME == "index.md"
    assert INDEX_HTML_FILENAME == "index.html"


def test_md_is_not_a_public_source_ext():
    """Only the builder's ``index.md`` is public; ``_plan.md`` and the like never leave."""
    assert ".md" not in ALLOWED_PUBLIC_FILE_EXTS
    assert ".md" not in COPYABLE_SOURCE_EXTS


def test_ai_reader_base_url_ends_with_fragment_key():
    """The prompt goes in the fragment, which never reaches a server."""
    assert AI_READER_BASE_URL.startswith("https://")
    assert AI_READER_BASE_URL.endswith("#q=")


def test_ai_reader_prompt_templates_have_placeholders():
    assert "{md_url}" in AI_READER_BLOG_PROMPT_TEMPLATE
    assert "{articles}" in AI_READER_SUBGROUP_PROMPT_TEMPLATE
    # Each formats with only its own placeholder.
    assert "U" in AI_READER_BLOG_PROMPT_TEMPLATE.format(md_url="U")
    assert "A" in AI_READER_SUBGROUP_PROMPT_TEMPLATE.format(articles="A")


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.constants",
        preview=False,
    )

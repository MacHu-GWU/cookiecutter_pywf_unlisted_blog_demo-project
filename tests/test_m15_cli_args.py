# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.m15_cli_args`` — CLI 路径参数解析.
"""

from cookiecutter_pywf_unlisted_blog_demo.m15_cli_args import normalize_str_list
from cookiecutter_pywf_unlisted_blog_demo.m15_cli_args import resolve_blog_path
from cookiecutter_pywf_unlisted_blog_demo.m15_cli_args import resolve_group_path
from cookiecutter_pywf_unlisted_blog_demo.m15_cli_args import resolve_subgroup_path

from cookiecutter_pywf_unlisted_blog_demo.paths import path_enum
import pytest


# ============================================================================
# Multi-value argument normalization in the CLI layer
# ============================================================================


class TestNormalizeStrList:
    def test_none(self):
        assert normalize_str_list(None) is None

    def test_single_string(self):
        assert normalize_str_list("a/b") == ["a/b"]

    def test_comma_separated_string(self):
        assert normalize_str_list("a/b,c/d") == ["a/b", "c/d"]

    def test_whitespace_trimmed(self):
        assert normalize_str_list(" a/b , c/d ") == ["a/b", "c/d"]

    def test_tuple_from_fire(self):
        assert normalize_str_list(("a/b", "c/d")) == ["a/b", "c/d"]

    def test_list(self):
        assert normalize_str_list(["a/b"]) == ["a/b"]

    def test_empty_string_means_no_filter(self):
        assert normalize_str_list("") is None

    def test_empty_list_means_no_filter(self):
        assert normalize_str_list([]) is None


# ============================================================================
# resolve_*_path 系列
# ============================================================================

_BLOGS_DIR = path_enum.dir_blogs

_PROJECT_ROOT = path_enum.dir_project_root


class TestResolveGroupPath:
    def test_absolute_path(self):
        abspath = _BLOGS_DIR / "by-topic"
        assert resolve_group_path(str(abspath)) == abspath

    def test_repo_relative(self):
        assert resolve_group_path("blogs/by-topic") == _BLOGS_DIR / "by-topic"

    def test_blogs_relative(self):
        assert resolve_group_path("by-topic") == _BLOGS_DIR / "by-topic"

    def test_too_deep_raises(self):
        with pytest.raises(ValueError, match="1 level"):
            resolve_group_path("by-topic/sub")

    def test_invalid_folder_name(self):
        with pytest.raises(ValueError, match="invalid group folder name"):
            resolve_group_path("blogs/.hidden")

    def test_outside_blogs_raises(self):
        with pytest.raises(ValueError, match="not under blogs"):
            resolve_group_path("/tmp/not-blogs/group")


class TestResolveSubgroupPath:
    def test_absolute_path(self):
        abspath = _BLOGS_DIR / "by-topic" / "ai-paradigm"
        assert resolve_subgroup_path(str(abspath)) == abspath

    def test_repo_relative(self):
        expected = _BLOGS_DIR / "by-topic" / "ai-paradigm"
        assert resolve_subgroup_path("blogs/by-topic/ai-paradigm") == expected

    def test_blogs_relative(self):
        expected = _BLOGS_DIR / "by-topic" / "ai-paradigm"
        assert resolve_subgroup_path("by-topic/ai-paradigm") == expected

    def test_wrong_depth_raises(self):
        with pytest.raises(ValueError, match="2 levels"):
            resolve_subgroup_path("by-topic")

    def test_invalid_subgroup_name(self):
        with pytest.raises(ValueError, match="invalid subgroup folder name"):
            resolve_subgroup_path("by-topic/.bad")


class TestResolveBlogPath:
    def test_absolute_path(self):
        abspath = _BLOGS_DIR / "by-topic" / "ai-paradigm" / "01-my-blog"
        assert resolve_blog_path(str(abspath)) == abspath

    def test_repo_relative(self):
        expected = _BLOGS_DIR / "by-topic" / "ai-paradigm" / "01-my-blog"
        assert resolve_blog_path("blogs/by-topic/ai-paradigm/01-my-blog") == expected

    def test_blogs_relative(self):
        expected = _BLOGS_DIR / "by-topic" / "ai-paradigm" / "01-my-blog"
        assert resolve_blog_path("by-topic/ai-paradigm/01-my-blog") == expected

    def test_wrong_depth_raises(self):
        with pytest.raises(ValueError, match="3 levels"):
            resolve_blog_path("by-topic/ai-paradigm")

    def test_blog_folder_must_start_with_digit(self):
        with pytest.raises(ValueError, match="must start with digit"):
            resolve_blog_path("by-topic/ai-paradigm/no-digit-prefix")


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m15_cli_args",
        preview=False,
    )

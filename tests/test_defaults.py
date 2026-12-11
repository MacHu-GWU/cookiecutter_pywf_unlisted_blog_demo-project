# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.defaults`` — 环境变量加载与路径解析.
"""

import pytest

from cookiecutter_pywf_unlisted_blog_demo.constants import EnvVarNameEnum
from cookiecutter_pywf_unlisted_blog_demo.defaults import load_r2_bucket
from cookiecutter_pywf_unlisted_blog_demo.defaults import load_r2_domain
from cookiecutter_pywf_unlisted_blog_demo.defaults import load_r2_prefix
from cookiecutter_pywf_unlisted_blog_demo.defaults import resolve_blog_path
from cookiecutter_pywf_unlisted_blog_demo.defaults import resolve_group_path
from cookiecutter_pywf_unlisted_blog_demo.defaults import resolve_subgroup_path
from cookiecutter_pywf_unlisted_blog_demo.paths import path_enum


# ============================================================================
# load_r2_* 系列
# ============================================================================


class TestLoadR2Bucket:
    def test_explicit_value(self):
        assert load_r2_bucket("my-bucket") == "my-bucket"

    def test_from_env(self, monkeypatch):
        monkeypatch.setenv(EnvVarNameEnum.r2_bucket_name.value, "env-bucket")
        assert load_r2_bucket(None) == "env-bucket"

    def test_missing_raises(self, monkeypatch):
        monkeypatch.delenv(EnvVarNameEnum.r2_bucket_name.value, raising=False)
        with pytest.raises(ValueError, match="UBDEMO_R2_BUCKET_NAME"):
            load_r2_bucket(None)

    def test_explicit_overrides_env(self, monkeypatch):
        monkeypatch.setenv(EnvVarNameEnum.r2_bucket_name.value, "env-bucket")
        assert load_r2_bucket("explicit") == "explicit"


class TestLoadR2Domain:
    def test_explicit_value(self):
        assert load_r2_domain("example.com") == "example.com"

    def test_from_env(self, monkeypatch):
        monkeypatch.setenv(EnvVarNameEnum.r2_domain_name.value, "env.com")
        assert load_r2_domain(None) == "env.com"

    def test_missing_raises(self, monkeypatch):
        monkeypatch.delenv(EnvVarNameEnum.r2_domain_name.value, raising=False)
        with pytest.raises(ValueError, match="UBDEMO_R2_DOMAIN_NAME"):
            load_r2_domain(None)


class TestLoadR2Prefix:
    def test_explicit_value(self):
        assert load_r2_prefix("my/prefix") == "my/prefix"

    def test_from_env(self, monkeypatch):
        monkeypatch.setenv(EnvVarNameEnum.r2_prefix_name.value, "env/prefix")
        assert load_r2_prefix(None) == "env/prefix"

    def test_missing_raises(self, monkeypatch):
        monkeypatch.delenv(EnvVarNameEnum.r2_prefix_name.value, raising=False)
        with pytest.raises(ValueError, match="UBDEMO_R2_PREFIX_NAME"):
            load_r2_prefix(None)

    def test_env_cli_loaded(self):
        assert path_enum.path_env_cli.is_file()
        assert load_r2_prefix() == "ubdemo-prefix/blogs"
        assert load_r2_domain() == "ubdemo-blogs.example.com"
        assert load_r2_bucket() == "ubdemo-seed-bucket"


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
        "cookiecutter_pywf_unlisted_blog_demo.defaults",
        preview=False,
    )

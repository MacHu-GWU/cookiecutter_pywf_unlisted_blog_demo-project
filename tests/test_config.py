# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.config import Config
from cookiecutter_pywf_unlisted_blog_demo.config import ConfigError

import pytest

from cookiecutter_pywf_unlisted_blog_demo.constants import EnvVarNameEnum

_VALUES = {
    "r2_bucket_name": "test-bucket",
    "r2_domain_name": "test.example.com",
    "r2_prefix_name": "test/prefix",
    "r2_access_key": "test-access-key",
    "r2_secret_key": "test-secret-key",
    "r2_endpoint": "https://account.r2.cloudflarestorage.com",
    "search_slug": "test-search-slug-value",
    "github_repo_url": "https://github.com/owner/repo",
}


@pytest.fixture
def clean_env(monkeypatch):
    """清掉所有配置环境变量, 让测试不受 mise 注入的值影响."""
    for member in EnvVarNameEnum:
        monkeypatch.delenv(member.value, raising=False)
    return monkeypatch


@pytest.fixture
def full_env(clean_env):
    for member in EnvVarNameEnum:
        clean_env.setenv(member.value, _VALUES[member.name])
    return clean_env


def test_fields_match_env_var_names():
    """Config 的字段和 EnvVarNameEnum 的成员一一对应, load 才能逐个读取."""
    fields = [f.name for f in Config.__dataclass_fields__.values()]
    assert fields == [member.name for member in EnvVarNameEnum]


class TestLoad:
    def test_from_env(self, full_env):
        config = Config.load()
        for name, value in _VALUES.items():
            assert getattr(config, name) == value

    def test_missing_env_is_empty(self, clean_env):
        config = Config.load()
        assert config == Config()

    def test_override_wins(self, full_env):
        config = Config.load(r2_bucket_name="explicit-bucket")
        assert config.r2_bucket_name == "explicit-bucket"
        assert config.r2_domain_name == _VALUES["r2_domain_name"]

    def test_empty_override_falls_back_to_env(self, full_env):
        config = Config.load(r2_bucket_name=None, r2_prefix_name="")
        assert config.r2_bucket_name == _VALUES["r2_bucket_name"]
        assert config.r2_prefix_name == _VALUES["r2_prefix_name"]

    def test_unknown_override_raises(self, clean_env):
        with pytest.raises(TypeError, match="bucket"):
            Config.load(bucket="x")


class TestRequire:
    def test_all_set(self, full_env):
        config = Config.load()
        config.require_link()
        config.require_r2()

    def test_link_needs_only_domain_and_prefix(self, clean_env):
        config = Config(r2_domain_name="d", r2_prefix_name="p")
        config.require_link()
        with pytest.raises(ConfigError):
            config.require_r2()

    def test_error_names_missing_env_vars(self, clean_env):
        config = Config(r2_bucket_name="b", r2_domain_name="d", r2_prefix_name="p")
        with pytest.raises(ConfigError) as e:
            config.require_r2()
        message = str(e.value)
        assert "ULBLOG_R2_ACCESS_KEY" in message
        assert "ULBLOG_R2_SECRET_KEY" in message
        assert "ULBLOG_R2_ENDPOINT" in message
        assert "ULBLOG_R2_BUCKET_NAME" not in message

    def test_config_error_is_value_error(self):
        assert issubclass(ConfigError, ValueError)


def test_repr_hides_secrets(full_env):
    """敏感字段不进 repr, 打印配置或写日志时不会泄露凭据."""
    text = repr(Config.load())
    assert "test-bucket" in text
    assert "test-access-key" not in text
    assert "test-secret-key" not in text
    assert "r2.cloudflarestorage.com" not in text
    assert "test-search-slug-value" not in text


def test_search_settings_are_optional(clean_env):
    """R2 access needs neither the search slug nor the GitHub URL."""
    config = Config(**{k: v for k, v in _VALUES.items() if k.startswith("r2_")})
    config.require_r2()
    assert config.search_slug == ""
    assert config.github_repo_url == ""


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.config",
        preview=False,
    )

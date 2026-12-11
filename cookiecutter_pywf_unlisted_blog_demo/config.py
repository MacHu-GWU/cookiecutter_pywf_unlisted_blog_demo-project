# -*- coding: utf-8 -*-

"""
发布系统的全部配置: R2 bucket, 公开域名, prefix, 以及 R2 API 凭据.

配置只有一个来源: 环境变量, 名字定义在
:class:`~cookiecutter_pywf_unlisted_blog_demo.constants.EnvVarNameEnum`. 本仓库里由
``mise.toml`` 的 ``[env]`` 提供这些变量, 所以命令要通过 ``mise run`` 或
``mise exec --`` 运行. 不使用 ``.env`` 文件.
"""

from __future__ import annotations

import dataclasses
import os

from .constants import EnvVarNameEnum


class ConfigError(ValueError):
    """需要的配置项没有值."""


@dataclasses.dataclass(frozen=True)
class Config:
    """
    发布系统的配置. 用 :meth:`load` 创建, 用 :meth:`require` 检查一个命令需要的字段.

    字段名与 :class:`~cookiecutter_pywf_unlisted_blog_demo.constants.EnvVarNameEnum`
    的成员名相同. 敏感字段不进 ``repr``, 以免出现在日志里.
    """

    # fmt: off
    r2_bucket_name: str = ""  #: R2 bucket 名.
    r2_domain_name: str = ""  #: 公开域名, 例如 ``ubdemo-blogs.example.com``.
    r2_prefix_name: str = ""  #: bucket 内的 key 前缀, 也是公开 URL 的路径前缀.
    r2_access_key: str = dataclasses.field(default="", repr=False)  #: R2 Access Key ID.
    r2_secret_key: str = dataclasses.field(default="", repr=False)  #: R2 Secret Access Key.
    r2_endpoint: str = dataclasses.field(default="", repr=False)  #: R2 S3 API 端点.
    # fmt: on

    @classmethod
    def load(cls, **overrides: str | None) -> Config:
        """
        从环境变量读取全部配置.

        :param overrides: 字段名到值的映射. 非空的值优先于环境变量, 用于 CLI 上
            显式传入的参数; ``None`` 或空串表示不覆盖.
        :raises TypeError: ``overrides`` 里有未知的字段名.
        """
        unknown = set(overrides) - {member.name for member in EnvVarNameEnum}
        if unknown:
            raise TypeError(f"unknown config fields: {sorted(unknown)}")
        kwargs: dict[str, str] = {}
        for member in EnvVarNameEnum:
            explicit = overrides.get(member.name)
            if explicit:
                kwargs[member.name] = explicit
            else:
                kwargs[member.name] = os.environ.get(member.value, "")
        return cls(**kwargs)

    def require(self, *fields: str) -> None:
        """
        检查这些字段都有值.

        :raises ConfigError: 列出每个缺失字段对应的环境变量名.
        """
        missing = [
            EnvVarNameEnum[name].value for name in fields if not getattr(self, name)
        ]
        if missing:
            raise ConfigError(
                "config not set: "
                + ", ".join(missing)
                + ". Set them in the [env] section of mise.toml, and run the command "
                "through `mise run` or `mise exec --`."
            )

    def require_link(self) -> None:
        """检查拼公开链接所需的 ``domain`` 和 ``prefix``."""
        self.require("r2_domain_name", "r2_prefix_name")

    def require_r2(self) -> None:
        """检查访问 R2 所需的全部字段: bucket, domain, prefix 和三项凭据."""
        self.require(*(member.name for member in EnvVarNameEnum))

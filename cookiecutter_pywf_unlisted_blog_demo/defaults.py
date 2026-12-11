# -*- coding: utf-8 -*-

"""
CLI 参数默认值加载与路径解析.

- ``load_r2_*`` 系列: 优先用 CLI 显式传入值, 否则从环境变量回退, 都没有则报错.
- ``resolve_*_path`` 系列: 将 CLI 传入的路径 (绝对 / repo 相对 / blogs 相对)
  归一化为绝对路径, 并校验是否落在 ``blogs/`` 下且符合层级命名规范.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from .constants import EnvVarNameEnum
from .paths import path_enum
from .scanner import is_valid_group_folder_name
from .scanner import is_valid_blog_folder_name

if path_enum.path_env_cli.is_file():
    load_dotenv(path_enum.path_env_cli)


# ============================================================================
# 环境变量加载
# ============================================================================


def _load_r2_env(
    explicit: str | None,
    env_var: EnvVarNameEnum,
    label: str,
) -> str:
    """优先用显式值, 否则读环境变量, 都没有则报错."""
    if explicit:
        return explicit
    value = os.environ.get(env_var.value)
    if not value:
        raise ValueError(f"{label} not provided and env var {env_var.value} is not set")
    return value


def load_r2_bucket(bucket: str | None = None) -> str:
    """返回 R2 bucket 名. 优先用显式值, 否则读环境变量."""
    return _load_r2_env(bucket, EnvVarNameEnum.r2_bucket_name, "bucket")


def load_r2_domain(domain: str | None = None) -> str:
    """返回 R2 domain 名. 优先用显式值, 否则读环境变量."""
    return _load_r2_env(domain, EnvVarNameEnum.r2_domain_name, "domain")


def load_r2_prefix(prefix: str | None = None) -> str:
    """返回 R2 prefix 名. 优先用显式值, 否则读环境变量."""
    return _load_r2_env(prefix, EnvVarNameEnum.r2_prefix_name, "prefix")


# ============================================================================
# 路径解析
# ============================================================================

_BLOGS_DIR_NAME = "blogs"


def _to_absolute(raw: str) -> Path:
    """
    将 CLI 输入的路径归一化为绝对路径.

    支持三种形式:
    1. 绝对路径: 直接用.
    2. 以 ``blogs/`` 开头的 repo 相对路径: 拼上 repo root.
    3. 其他: 视为 blogs 目录下的相对路径, 拼上 ``<repo_root>/blogs/``.
    """
    p = Path(raw)
    if p.is_absolute():
        return p
    # repo-relative: starts with "blogs/..." or is exactly "blogs"
    parts = p.parts
    if parts and parts[0] == _BLOGS_DIR_NAME:
        return path_enum.dir_project_root / p
    # blogs-relative
    return path_enum.dir_blogs / p


def _check_under_blogs(abspath: Path) -> None:
    """确保路径在 blogs/ 目录下."""
    try:
        abspath.relative_to(path_enum.dir_blogs)
    except ValueError:
        raise ValueError(
            f"path is not under blogs directory: {abspath}\n"
            f"  expected under: {path_enum.dir_blogs}"
        )


# 每一层的名称、校验函数、错误提示. 按 group → subgroup → blog 顺序排列.
_LEVEL_VALIDATORS: list[tuple[str, callable, str]] = [
    ("group", is_valid_group_folder_name, "invalid group folder name: {!r}"),
    ("subgroup", is_valid_group_folder_name, "invalid subgroup folder name: {!r}"),
    (
        "blog",
        is_valid_blog_folder_name,
        "invalid blog folder name (must start with digit): {!r}",
    ),
]


def _resolve_path(raw: str, depth: int, label: str) -> Path:
    """解析并校验 blogs/ 下指定深度的路径.

    :param depth: 期望的目录层级深度 (group=1, subgroup=2, blog=3).
    :param label: 用于错误消息的层级名称.
    """
    abspath = _to_absolute(raw)
    _check_under_blogs(abspath)
    rel = abspath.relative_to(path_enum.dir_blogs)
    parts = rel.parts
    if len(parts) != depth:
        raise ValueError(
            f"{label} path should be {depth} level{'s' if depth > 1 else ''} "
            f"under blogs/, got {len(parts)}: {rel}"
        )
    for i in range(depth):
        _, validator, err_tpl = _LEVEL_VALIDATORS[i]
        if not validator(parts[i]):
            raise ValueError(err_tpl.format(parts[i]))
    return abspath


def resolve_group_path(raw: str) -> Path:
    """解析 group 路径: ``blogs/<group>/``."""
    return _resolve_path(raw, depth=1, label="group")


def resolve_subgroup_path(raw: str) -> Path:
    """解析 subgroup 路径: ``blogs/<group>/<subgroup>/``."""
    return _resolve_path(raw, depth=2, label="subgroup")


def resolve_blog_path(raw: str) -> Path:
    """解析 blog 路径: ``blogs/<group>/<subgroup>/<seq>-<slug>/``."""
    return _resolve_path(raw, depth=3, label="blog")

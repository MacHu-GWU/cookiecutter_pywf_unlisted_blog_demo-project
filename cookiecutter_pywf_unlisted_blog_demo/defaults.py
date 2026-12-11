# -*- coding: utf-8 -*-

"""
Resolution of CLI path arguments.

The ``resolve_*_path`` functions normalize a path passed on the CLI (absolute,
repo-relative, or blogs-relative) to an absolute path, and check that it lies under
``blogs/`` and follows the naming rules of its level.
For config values (bucket, domain, prefix, credentials) see :mod:`.config`.
"""

from __future__ import annotations

from pathlib import Path

from .paths import path_enum
from .scanner import is_valid_group_folder_name
from .scanner import is_valid_blog_folder_name

# ============================================================================
# Path resolution
# ============================================================================

_BLOGS_DIR_NAME = "blogs"


def _to_absolute(raw: str) -> Path:
    """
    Normalize a path given on the CLI to an absolute path.

    Three forms are supported:
    1. Absolute path: used as is.
    2. Repo-relative path starting with ``blogs/``: joined to the repo root.
    3. Anything else: treated as relative to the blogs directory and joined to
       ``<repo_root>/blogs/``.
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
    """Ensure the path is under the blogs/ directory."""
    try:
        abspath.relative_to(path_enum.dir_blogs)
    except ValueError:
        raise ValueError(
            f"path is not under blogs directory: {abspath}\n"
            f"  expected under: {path_enum.dir_blogs}"
        )


# Name, validator, and error message of each level, ordered group → subgroup → blog.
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
    """Resolve and validate a path at the given depth under blogs/.

    :param depth: Expected directory depth (group=1, subgroup=2, blog=3).
    :param label: Level name used in error messages.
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
    """Resolve a group path: ``blogs/<group>/``."""
    return _resolve_path(raw, depth=1, label="group")


def resolve_subgroup_path(raw: str) -> Path:
    """Resolve a subgroup path: ``blogs/<group>/<subgroup>/``."""
    return _resolve_path(raw, depth=2, label="subgroup")


def resolve_blog_path(raw: str) -> Path:
    """Resolve a blog path: ``blogs/<group>/<subgroup>/<seq>-<slug>/``."""
    return _resolve_path(raw, depth=3, label="blog")

# -*- coding: utf-8 -*-

"""
The build manifest: what the last real build was made from, so ``publish``
and ``delete-orphans`` can refuse to act on a stale or incomplete build.

A real build writes ``<dir_built>-manifest.json`` next to the output folder
(``tmp/blogs-manifest.json`` by default), never inside it, so the output root
still holds only ``<blog_id>/`` folders and nothing new can be uploaded. It
records:

- the ``domain`` and ``prefix`` the absolute links were built with;
- a fingerprint of the sources: the relative path, size and mtime of every
  file the build reads (each ``README.md`` and each copyable asset). Only
  ``stat`` is called, no file is read, so the check costs milliseconds even
  for a large tree. Editing ``_plan.md`` or other local-only files does not
  make the build stale;
- the pages the build skipped (no VALID ``blog_id``) and the draft posts.

**Why mtime and not a content hash:** it is the cheapest signal that is never
wrong in the dangerous direction. A file whose content changed always has a new
mtime; the reverse (a ``touch`` or a ``git checkout`` with no real change)
only asks for one more build.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

from .utils import is_copyable_asset

#: Suffix added to the output folder name to get the manifest file name.
MANIFEST_SUFFIX = "-manifest.json"

_README = "README.md"


class StaleBuildError(RuntimeError):
    """The build output does not match the current sources or config: build again."""


@dataclasses.dataclass(frozen=True)
class BuildManifest:
    """What one real build was made from."""

    # fmt: off
    domain: str  #: Public domain used for the absolute links.
    prefix: str  #: Public URL prefix used for the absolute links.
    fingerprint: str  #: :func:`fingerprint_sources` of the source tree.
    skipped: list[str] = dataclasses.field(default_factory=list)  #: Source paths skipped for a bad ``blog_id``.
    drafts: list[str] = dataclasses.field(default_factory=list)  #: Source paths of the draft posts.
    # fmt: on


def manifest_path(dir_built: Path) -> Path:
    """``<dir_built>-manifest.json``, next to the output folder."""
    return dir_built.with_name(dir_built.name + MANIFEST_SUFFIX)


def fingerprint_sources(dir_blogs: Path) -> str:
    """
    SHA-256 over ``(relative path, size, mtime_ns)`` of every file the build
    reads under ``dir_blogs``: each ``README.md`` and each copyable asset.
    """
    digest = hashlib.sha256()
    for path in sorted(dir_blogs.rglob("*")):
        if not path.is_file():
            continue
        if path.name != _README and not is_copyable_asset(path):
            continue
        st = path.stat()
        rel = path.relative_to(dir_blogs).as_posix()
        digest.update(f"{rel}\0{st.st_size}\0{st.st_mtime_ns}\n".encode("utf-8"))
    return digest.hexdigest()


def write_build_manifest(
    dir_built: Path,
    dir_blogs: Path,
    domain: str,
    prefix: str,
    skipped: list[str] | None = None,
    drafts: list[str] | None = None,
) -> Path:
    """Write the manifest of a build that just finished; returns its path."""
    manifest = BuildManifest(
        domain=domain,
        prefix=prefix,
        fingerprint=fingerprint_sources(dir_blogs),
        skipped=list(skipped or []),
        drafts=list(drafts or []),
    )
    path = manifest_path(dir_built)
    path.write_text(
        json.dumps(dataclasses.asdict(manifest), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def read_build_manifest(dir_built: Path) -> BuildManifest | None:
    """The manifest of the last real build, or ``None`` if there is none."""
    path = manifest_path(dir_built)
    if not path.is_file():
        return None
    return BuildManifest(**json.loads(path.read_text(encoding="utf-8")))


def check_build_is_fresh(
    dir_built: Path,
    dir_blogs: Path,
    domain: str,
    prefix: str,
) -> BuildManifest:
    """
    Make sure ``dir_built`` was built from the current sources and config.

    :raises StaleBuildError: no manifest, another domain or prefix, or a source
        file added, removed or changed since the build.
    """
    manifest = read_build_manifest(dir_built)
    hint = "Run `mise run ulblog-build-real-run`, then retry."
    if manifest is None:
        raise StaleBuildError(
            f"🚨 No build manifest at {manifest_path(dir_built)}: "
            f"the output was not made by a real build. {hint}"
        )
    if (manifest.domain, manifest.prefix.strip("/")) != (domain, prefix.strip("/")):
        raise StaleBuildError(
            f"🚨 The build used domain={manifest.domain!r} prefix={manifest.prefix!r}, "
            f"the config now says domain={domain!r} prefix={prefix!r}. {hint}"
        )
    if manifest.fingerprint != fingerprint_sources(dir_blogs):
        raise StaleBuildError(
            f"🚨 Files under {dir_blogs} changed since the last build. {hint}"
        )
    return manifest

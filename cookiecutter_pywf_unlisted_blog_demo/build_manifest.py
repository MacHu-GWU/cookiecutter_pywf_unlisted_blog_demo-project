# -*- coding: utf-8 -*-

"""
The build manifest: what the last real build was made from, so ``publish``
and ``delete-orphans`` can refuse to act on a stale or incomplete build.

A real build writes ``<dir_built>-manifest.json`` next to the output folder
(``tmp/build/blogs-manifest.json`` by default), never inside it, so the output root
still holds only ``<blog_id>/`` folders and nothing new can be uploaded. It
records:

- the ``domain`` and ``prefix`` the absolute links were built with;
- a fingerprint of the sources: the relative path, size and mtime of every
  file the build reads (each ``README.md`` and each copyable asset). Only
  ``stat`` is called, no file is read, so the check costs milliseconds even
  for a large tree. Editing ``_plan.md`` or other local-only files does not
  make the build stale;
- the pages the build skipped (no VALID ``blog_id``) and the draft posts;
- every file the build wrote under the output folder, with its source README,
  ``blog_id``, MD5 and size (:class:`BuiltObject`). The build workers hash
  each file as they write it, so ``publish`` compares against R2 without
  reading the output again;
- a SHA-256 of the search page slug (``""`` without a search page), so a
  slug rotated in the config but not rebuilt is caught. The slug itself is
  not stored.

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
class BuiltObject:
    """One file the build wrote under the output folder."""

    # fmt: off
    key: str  #: Path relative to the output folder (the R2 key minus the prefix), POSIX.
    source: str  #: Source README relative to the repo root, ``""`` for vendor files and the search page.
    blog_id: str  #: The page's ``blog_id``, ``""`` for vendor files and the search page.
    md5: str  #: MD5 hex of the bytes written; R2 returns it as the ETag.
    size: int  #: Size in bytes.
    # fmt: on


def hash_file(path: Path) -> tuple[str, int]:
    """``(md5 hex, size)`` of one file."""
    data = path.read_bytes()
    return hashlib.md5(data).hexdigest(), len(data)


@dataclasses.dataclass(frozen=True)
class BuildManifest:
    """What one real build was made from."""

    # fmt: off
    domain: str  #: Public domain used for the absolute links.
    prefix: str  #: Public URL prefix used for the absolute links.
    fingerprint: str  #: :func:`fingerprint_sources` of the source tree.
    skipped: list[str] = dataclasses.field(default_factory=list)  #: Source paths skipped for a bad ``blog_id``.
    drafts: list[str] = dataclasses.field(default_factory=list)  #: Source paths of the draft posts.
    search_slug_sha256: str = ""  #: :func:`hash_search_slug` of the search page slug.
    objects: list[BuiltObject] = dataclasses.field(default_factory=list)  #: Every file written, sorted by source then key.
    # fmt: on


def hash_search_slug(search_slug: str) -> str:
    """SHA-256 hex of the slug, or ``""`` for no search page."""
    if not search_slug:
        return ""
    return hashlib.sha256(search_slug.encode("utf-8")).hexdigest()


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
    search_slug: str = "",
    objects: list[BuiltObject] | None = None,
) -> Path:
    """Write the manifest of a build that just finished; returns its path."""
    manifest = BuildManifest(
        domain=domain,
        prefix=prefix,
        fingerprint=fingerprint_sources(dir_blogs),
        skipped=list(skipped or []),
        drafts=list(drafts or []),
        search_slug_sha256=hash_search_slug(search_slug),
        objects=list(objects or []),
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
    data = json.loads(path.read_text(encoding="utf-8"))
    data["objects"] = [BuiltObject(**o) for o in data.get("objects", [])]
    return BuildManifest(**data)


def check_build_is_fresh(
    dir_built: Path,
    dir_blogs: Path,
    domain: str,
    prefix: str,
    search_slug: str = "",
) -> BuildManifest:
    """
    Make sure ``dir_built`` was built from the current sources and config.

    :param search_slug: the search page slug in the config, ``""`` for none.

    :raises StaleBuildError: no manifest, another domain or prefix, another
        search page slug, or a source file added, removed or changed since the
        build.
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
    if manifest.search_slug_sha256 != hash_search_slug(search_slug):
        if not manifest.search_slug_sha256:
            what = (
                "ULBLOG_SEARCH_SLUG is set now, but the last build ran without "
                "it, so it has no search page"
            )
        elif not search_slug:
            what = (
                "the last build has a search page, but ULBLOG_SEARCH_SLUG is "
                "not set now"
            )
        else:
            what = (
                "ULBLOG_SEARCH_SLUG differs from the one the last build used "
                "(was the slug rotated?)"
            )
        raise StaleBuildError(f"🚨 Search page: {what}. {hint}")
    if manifest.fingerprint != fingerprint_sources(dir_blogs):
        raise StaleBuildError(
            f"🚨 Files under {dir_blogs} changed since the last build. {hint}"
        )
    return manifest

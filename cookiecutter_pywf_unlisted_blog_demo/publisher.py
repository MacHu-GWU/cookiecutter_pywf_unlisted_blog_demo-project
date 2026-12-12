# -*- coding: utf-8 -*-

"""
Blog publishing pipeline: sync the local build output in ``tmp/build/blogs/`` to
Cloudflare R2 (over the S3 protocol).

Input: the ``<blog_id>/index.html`` files rendered by :mod:`.builder` under
:attr:`cookiecutter_pywf_unlisted_blog_demo.paths.PathEnum.dir_tmp_blogs`, plus
the image copies next to them. The directory tree maps one to one onto the
``<prefix>/`` prefix of the R2 bucket.

Output: a series of ``PutObject`` calls against the R2 bucket.
:func:`publish_all_blogs` **only uploads** and never deletes an R2 object;
deleting orphans is the separate :func:`delete_r2_orphans`.

Design and constraints:

- ``real_run`` semantics: the default ``False`` means dry-run (report only, touch
  nothing). A real upload or delete requires an explicit ``real_run=True``:
  dangerous actions are always opt-in.
- Idempotent upload: an object already on R2 whose MD5 matches the local file
  is skipped, saving PUT requests and time. The comparison is local file MD5
  against the R2 object ETag (for a single-part upload the ETag is the MD5 hex).
- The ``put_object`` API always does a single-part upload (unlike
  ``upload_file``, which splits at an 8 MB threshold), so the ETag always equals
  the file MD5. Our files are far below the multipart threshold, but the file
  size is still checked before upload, and anything over ``_MAX_OBJECT_BYTES``
  fails fast.
- Each upload also sends the ``ContentMD5`` header, so R2 verifies the request
  body server side and rejects a mismatch: one more guard against network
  corruption.
- ``Content-Type`` is set explicitly: ``.html`` → ``text/html``, images by
  extension; other extensions use the :mod:`mimetypes` guess, falling back to
  ``application/octet-stream``.
- Stale-build guard: given ``dir_blogs`` (the CLI always passes it), both
  functions first check the build manifest (:mod:`.build_manifest`) and
  refuse a build made from other sources, domain or prefix.
- Orphan guard: :func:`delete_r2_orphans` also refuses when the last build
  skipped a page (its objects would look like orphans), or when an orphan's
  ``blog_id`` still appears in a README under ``dir_blogs`` that is not a
  draft (the page was meant to stay; the build just did not produce it).
  Marking a post ``draft: true`` is how to take it down on purpose.
- Shared vendor files: the one file under ``_vendor/``
  (:data:`~.constants.MERMAID_VENDOR_PATH`) is uploaded too, accepted by its
  exact path (``.js`` is not in the extension allowlist). Its path carries
  the version, so its bytes never change: it is uploaded with an immutable
  ``Cache-Control``. Nothing under ``<prefix>/_vendor/`` is ever an orphan: an
  old mermaid version stays for readers who still hold an old page.
- Concurrency: the build workers hash each file they write and the build
  manifest records it; publish lists the remote ETags once, compares in the
  main thread, and runs the PutObject calls in a thread pool (see
  :func:`publish_all_blogs`).
- The search page slug is masked as ``<search-page>`` in every log line,
  except one: a real run ends with the full search page URL, for the user
  who runs it. Dry runs (which agents run) never show it.
- Reports and logs are in key alphabetical order, so two runs on the same
  input produce identical PublishReports, which makes them easy to diff.
"""

from __future__ import annotations

import typing as T
import base64
import dataclasses
import hashlib
import mimetypes
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed
from pathlib import Path

from .constants import ALLOWED_PUBLIC_FILE_EXTS
from .constants import INDEX_HTML_FILENAME
from .constants import MERMAID_VENDOR_PATH
from .constants import RAW_MD_FILENAME
from .constants import VENDOR_DIRNAME
from .build_manifest import BuildManifest
from .build_manifest import StaleBuildError
from .build_manifest import check_build_is_fresh
from .parser import parse_blog
from .logger import logger
from .paths import path_enum

if T.TYPE_CHECKING:  # pragma: no cover
    from mypy_boto3_s3.client import S3Client


# Extensions the publisher accepts: same as
# :data:`cookiecutter_pywf_unlisted_blog_demo.constants.ALLOWED_PUBLIC_FILE_EXTS`.
# Any file outside the allowlist (e.g. ``.DS_Store`` / ``Thumbs.db`` / temp files)
# is never uploaded, so even if it lands in ``tmp/build/blogs/`` by mistake it cannot
# pollute R2.
_ALLOWED_OBJECT_EXTS = ALLOWED_PUBLIC_FILE_EXTS


_EXPLICIT_CONTENT_TYPES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".md": "text/markdown; charset=utf-8",
}

# Cache header for the versioned vendor file: its bytes never change under one
# path, so browsers and Cloudflare may keep it for a year without revalidating.
_IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"

#: Default number of threads :func:`publish_all_blogs` uses to hash local
#: files and to upload. The work is network bound, so this is not tied to the
#: CPU count.
DEFAULT_PUBLISH_WORKERS = 16

# Hard limit for a single-part PutObject. AWS / R2 actually allow 5 GB, but in a
# blog any object > 5 MB is a red flag (an uncompressed image, a stray video).
# Fail fast so the author looks into why.
_MAX_OBJECT_BYTES = 5 * 1024 * 1024


def _guess_content_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in _EXPLICIT_CONTENT_TYPES:
        return _EXPLICIT_CONTENT_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def _md5_digest(data: bytes) -> bytes:
    return hashlib.md5(data).digest()


# Three actions: missing remotely → create; remote ETag differs → update;
# matches → skip (counted separately in SkippedObject). Plain str instead of an
# Enum so JSON reports contain strings directly and callers / AI need not import
# an enum.
PUBLISH_ACTION_CREATE = "create"
PUBLISH_ACTION_UPDATE = "update"


@dataclasses.dataclass(frozen=True)
class PublishedObject:
    """Local path, remote key and public URL of one successful upload (or, in
    dry-run, one that would be uploaded)."""

    # fmt: off
    local_path: Path
    s3_key: str
    s3_url: str  # full public URL, like https://<domain>/<s3_key>
    size: int
    content_type: str
    action: str  # PUBLISH_ACTION_CREATE or PUBLISH_ACTION_UPDATE
    # fmt: on


@dataclasses.dataclass(frozen=True)
class SkippedObject:
    """An object skipped because it already exists remotely with the same MD5."""

    # fmt: off
    local_path: Path
    s3_key: str
    s3_url: str
    etag: str
    # fmt: on


@dataclasses.dataclass(frozen=True)
class PublishReport:
    """Return value of :func:`publish_all_blogs`, for CLI reporting and test assertions."""

    # fmt: off
    bucket: str
    prefix: str
    real_run: bool
    uploaded: list[PublishedObject]
    skipped: list[SkippedObject]
    # fmt: on


@dataclasses.dataclass(frozen=True)
class DeleteReport:
    """Return value of :func:`delete_r2_orphans`."""

    # fmt: off
    bucket: str
    prefix: str
    real_run: bool
    orphans: list[str]
    deleted: list[str]
    # fmt: on


def _iter_local_files(dir_built: Path) -> T.Iterator[Path]:
    """
    Yield, in sorted order, the files under ``dir_built`` that should be uploaded.

    **Strict filtering**, two invariants:

    1. **Directory layout** — only exactly two levels,
       ``dir_built/<blog_id>/<filename>``, are accepted:

       - Files directly under the ``dir_built/`` root (typically ``.DS_Store``)
         → ignored.
       - Subdirectories nested inside ``<blog_id>/`` → ignored (the current
         output model has none; one appearing is an anomaly).

    2. **Extension allowlist** — the suffix (case-insensitive) must be in
       :data:`_ALLOWED_OBJECT_EXTS`. Even under ``<blog_id>/``, a file with the
       wrong suffix (``.DS_Store`` in a subdirectory included) is blocked. This
       keeps platform clutter and temp files from ever going live.

       The one exception is the raw markdown, accepted by exact name
       (:data:`~cookiecutter_pywf_unlisted_blog_demo.constants.RAW_MD_FILENAME`):
       ``.md`` as an extension stays blocked, so a planning note such as
       ``_plan.md`` never goes live even if it lands in the output.

    3. **Vendor folder** — of ``dir_built/_vendor/`` only the exact
       :data:`~cookiecutter_pywf_unlisted_blog_demo.constants.MERMAID_VENDOR_PATH`
       is accepted (when the build wrote it); anything else there is ignored.
    """
    vendor_file = dir_built / MERMAID_VENDOR_PATH
    if vendor_file.is_file():
        yield vendor_file
    for blog_dir in sorted(
        p for p in dir_built.iterdir() if p.is_dir() and p.name != VENDOR_DIRNAME
    ):
        for entry in sorted(blog_dir.iterdir()):
            if not entry.is_file():
                continue
            if (
                entry.name == RAW_MD_FILENAME
                or entry.suffix.lower() in _ALLOWED_OBJECT_EXTS
            ):
                yield entry


def _build_s3_key(local_path: Path, dir_built: Path, prefix: str) -> str:
    rel = local_path.relative_to(dir_built).as_posix()
    return f"{prefix.strip('/')}/{rel}"


def _key_to_url(domain: str, key: str) -> str:
    """Turn an R2 bucket key into its public URL (for logs and reports)."""
    return f"https://{domain.strip('/')}/{key.lstrip('/')}"


def _fetch_remote_etag_map(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
) -> dict[str, str]:
    """
    Fetch the key and ETag (quotes stripped) of every object under
    ``<bucket>/<prefix>/`` in one pass, as a ``{key: etag}`` map.

    Uses ListObjectsV2 (the paginator handles the 1000-per-page paging), which
    saves N-1 round trips over a ``HeadObject`` per key: for a few hundred
    objects, tens of seconds become sub-second. ListObjectsV2 returns the ETag
    by default, so no extra metadata parameter is needed.

    Note: the trailing ``/`` in ``<prefix>/`` is required, otherwise sibling
    prefixes (e.g. ``<prefix>-backup/``) would match too.
    """
    result: dict[str, str] = {}
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=f"{prefix}/"):
        for obj in page.get("Contents", []):
            result[obj["Key"]] = obj["ETag"].strip('"')
    return result


def _validate_dir_built(dir_built: Path) -> None:
    if not dir_built.exists():
        raise FileNotFoundError(
            f"built directory does not exist: {dir_built} "
            f"(did you run `ulblog build --real-run` first?)"
        )
    if not dir_built.is_dir():
        raise NotADirectoryError(f"built path is not a directory: {dir_built}")


def publish_all_blogs(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
    domain: str,
    dir_built: Path | None = None,
    real_run: bool = False,
    verbose: bool = False,
    dir_blogs: Path | None = None,
    workers: int = DEFAULT_PUBLISH_WORKERS,
    search_slug: str = "",
) -> PublishReport:
    """
    Sync every file under ``dir_built`` to ``s3://<bucket>/<prefix>/``.

    Workflow, in three stages:

    1. One ListObjectsV2 pass fetches every remote key and ETag (1000 per
       page, no HEAD requests). The local MD5s come from the build manifest:
       the build workers hashed each file as they wrote it
       (:class:`~.build_manifest.BuiltObject`), so nothing is read here; the
       output must hold exactly the files the manifest lists. Without
       ``dir_blogs`` (no manifest check), a thread pool hashes the files while
       the listing runs. Each key is ``<prefix>/<relative path>``.
    2. **Main thread.** Every local file is compared against the ETag map, in
       sorted order: remote ETag equals local MD5 → skipped; missing →
       create; differs → update.
    3. **Concurrent.** With ``real_run=True``, a thread pool sends a PutObject
       (with ``Content-Type`` and ``ContentMD5``) per create/update, logging
       ``⬆️ [i/n] <key>`` as each finishes (so in completion order). With
       ``real_run=False`` (the default), no write request is sent.

    Then a summary in the folder order of ``blogs/``: one block per source
    README with its created / updated files, the vendor file and the search
    page last, and the counts. The search page slug is masked in every log
    line (:func:`mask_search_slug`); a real run then prints the full search
    page URL as its last line.

    This function **never deletes** an R2 object — use
    :func:`delete_r2_orphans` for that.

    :param s3_client: an authenticated boto3 S3 client.
    :param bucket: R2 bucket name, e.g. ``ubdemo-seed-bucket``.
    :param prefix: prefix inside the bucket. Leading and trailing ``/`` are
        stripped.
    :param domain: public domain, e.g. ``ubdemo-blogs.example.com``. Only used
        to show full URLs in logs and reports; it does not affect where objects
        are uploaded.
    :param dir_built: local build output root, defaults to
        :attr:`PathEnum.dir_tmp_blogs`.
    :param real_run: defaults to ``False``, i.e. dry-run. Only ``True`` uploads.
    :param verbose: defaults to ``False`` (silent). ``True`` logs progress per
        file.
    :param dir_blogs: the source folder. When given, the build manifest must
        match it and ``domain`` / ``prefix`` (:func:`~.build_manifest.check_build_is_fresh`);
        ``None`` skips the check.
    :param workers: threads for hashing and for uploading, defaults to
        :data:`DEFAULT_PUBLISH_WORKERS`; ``1`` is serial.
    :param search_slug: the search page slug in the config (``""`` for none),
        checked against the build manifest together with ``dir_blogs``.

    :returns: :class:`PublishReport`.

    :raises FileNotFoundError: ``dir_built`` does not exist.
    :raises NotADirectoryError: ``dir_built`` is not a directory.
    :raises ValueError: a file exceeds the single-part upload size limit.
    :raises ~.build_manifest.StaleBuildError: the build does not match
        ``dir_blogs`` or the config, or files were added to or removed from
        the output after the build.
    """
    with logger.disabled(disable=not verbose):
        return _publish_all_blogs_impl(
            s3_client=s3_client,
            bucket=bucket,
            prefix=prefix,
            domain=domain,
            dir_built=dir_built,
            real_run=real_run,
            dir_blogs=dir_blogs,
            workers=workers,
            search_slug=search_slug,
        )


def _validate_file_size(local_path: Path, size: int) -> None:
    """Check one file's size and fail fast if it exceeds the limit."""
    if size > _MAX_OBJECT_BYTES:
        raise ValueError(
            f"object too large for single-part PUT: {local_path} "
            f"is {size} bytes (limit {_MAX_OBJECT_BYTES}). "
            f"This guard exists because multipart uploads break the "
            f"`ETag == MD5` invariant we rely on for idempotent sync."
        )


@dataclasses.dataclass(frozen=True)
class _LocalFile:
    """One local file with its MD5: from the build manifest, or hashed here."""

    # fmt: off
    path: Path
    size: int
    md5_digest: bytes
    source: str = ""  # source README relative to the repo root, "" if unknown
    # fmt: on


def _hash_local_file(local_path: Path) -> _LocalFile:
    """Read one file and hash it (runs in a worker thread)."""
    size = local_path.stat().st_size
    _validate_file_size(local_path, size)
    return _LocalFile(
        path=local_path,
        size=size,
        md5_digest=_md5_digest(local_path.read_bytes()),
    )


def _local_files_from_manifest(
    dir_built: Path,
    manifest: BuildManifest,
) -> list[_LocalFile]:
    """
    The publishable files under ``dir_built`` with the MD5 the build recorded,
    so nothing is read or hashed again. The output must hold exactly the files
    the manifest lists (after the allowlist), or the build is stale.

    :raises ~.build_manifest.StaleBuildError: a file was added to or removed
        from the output after the build.
    """
    by_key = {o.key: o for o in manifest.objects}
    paths = list(_iter_local_files(dir_built))
    keys = {p.relative_to(dir_built).as_posix() for p in paths}
    unknown = sorted(keys - set(by_key))
    missing = sorted(set(by_key) - keys)
    if unknown or missing:
        raise StaleBuildError(
            "🚨 The build output changed after the build "
            f"(not in the manifest: {len(unknown)}, missing: {len(missing)}). "
            "Run `mise run ulblog-build-real-run`, then retry."
        )
    result: list[_LocalFile] = []
    for path in paths:
        o = by_key[path.relative_to(dir_built).as_posix()]
        _validate_file_size(path, o.size)
        result.append(
            _LocalFile(
                path=path,
                size=o.size,
                md5_digest=bytes.fromhex(o.md5),
                source=o.source,
            )
        )
    return result


def _plan_one_file(
    local: _LocalFile,
    dir_built: Path,
    prefix: str,
    domain: str,
    remote_etags: dict[str, str],
) -> SkippedObject | PublishedObject:
    """
    Compare one local file with the remote ETag map (main thread only):
    skip on a match, otherwise create (absent) or update (different).
    """
    key = _build_s3_key(local.path, dir_built, prefix)
    url = _key_to_url(domain, key)
    remote_etag = remote_etags.get(key)
    if remote_etag == local.md5_digest.hex():
        return SkippedObject(
            local_path=local.path, s3_key=key, s3_url=url, etag=remote_etag
        )
    return PublishedObject(
        local_path=local.path,
        s3_key=key,
        s3_url=url,
        size=local.size,
        content_type=_guess_content_type(local.path),
        action=PUBLISH_ACTION_CREATE if remote_etag is None else PUBLISH_ACTION_UPDATE,
    )


def _put_one_file(
    obj: PublishedObject,
    md5_digest: bytes,
    s3_client: "S3Client",
    bucket: str,
    dir_built: Path,
) -> PublishedObject:
    """
    PutObject one planned upload (runs in a worker thread; boto3 clients are
    thread safe). ``ContentMD5`` is the digest recorded by the build (or the
    hashing stage), so a file changed since then is rejected by R2 instead of
    uploaded unchecked.
    """
    extra: dict[str, str] = {}
    if obj.local_path == dir_built / MERMAID_VENDOR_PATH:
        extra["CacheControl"] = _IMMUTABLE_CACHE_CONTROL
    s3_client.put_object(
        Bucket=bucket,
        Key=obj.s3_key,
        Body=obj.local_path.read_bytes(),
        ContentType=obj.content_type,
        ContentMD5=base64.b64encode(md5_digest).decode("ascii"),
        **extra,
    )
    return obj


def mask_search_slug(text: str, search_slug: str) -> str:
    """Replace the search page slug in a key, URL or log line with ``<search-page>``."""
    if not search_slug:
        return text
    return text.replace(search_slug, "<search-page>")


def _format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.1f} MB"


_ACTION_EMOJI = {PUBLISH_ACTION_CREATE: "🟢", PUBLISH_ACTION_UPDATE: "🟡"}


def _log_summary(
    uploaded: list[PublishedObject],
    skipped: list[SkippedObject],
    sources: dict[str, str],
    dir_built: Path,
    real_run: bool,
    search_slug: str,
    search_url: str = "",
) -> None:
    """
    The final summary, in the folder order of ``blogs/``: one block per source
    README (``source  →  <blog_id>/``) listing its created / updated files,
    each with its absolute local path (📄) and public URL (🌐), both
    clickable in most terminals,
    then the vendor file and the search page. Unchanged files are only
    counted. Its shape (a ruler, indented blocks) is deliberately unlike the
    one-line-per-upload progress log above it.

    ``search_url``, when given, is printed in full as the last line: only a
    real run passes it (the user runs that; agents run the dry run, which
    keeps the slug masked).
    """
    verb = "" if real_run else "would "
    groups: dict[tuple[int, str, str], list[PublishedObject]] = {}
    for obj in uploaded:
        rel = obj.local_path.relative_to(dir_built).as_posix()
        top = rel.split("/", 1)[0]
        source = sources.get(obj.s3_key, "")
        # Page files first, in source order; then everything else by key.
        order = (0, source, top) if source else (1, "", top)
        groups.setdefault(order, []).append(obj)
    logger.ruler(f"📋 Summary ({'real run' if real_run else 'dry run'})", char="=")
    if not groups:
        logger.info("  nothing to upload: every file matches R2")
    for (_, source, top), objs in sorted(groups.items()):
        head = f"{source}  →  {top}/" if source else f"{top}/"
        logger.info(mask_search_slug(head, search_slug))
        for obj in sorted(objs, key=lambda o: o.s3_key):
            rel = obj.local_path.relative_to(dir_built / top).as_posix()
            lines = [
                f"    {_ACTION_EMOJI[obj.action]} {verb}{obj.action:<6}  "
                f"{rel}  ({_format_size(obj.size)})",
                f"        📄 {obj.local_path.resolve()}",
                f"        🌐 {obj.s3_url}",
            ]
            for line in lines:
                logger.info(mask_search_slug(line, search_slug))
    created = sum(1 for u in uploaded if u.action == PUBLISH_ACTION_CREATE)
    updated = sum(1 for u in uploaded if u.action == PUBLISH_ACTION_UPDATE)
    logger.info(
        f"🎉 done: 🟢 create={created}, 🟡 update={updated}, "
        f"🔵 skip={len(skipped)} (unchanged)"
    )
    if search_url:
        logger.info(f"🔎 search page: {search_url}")


def _publish_all_blogs_impl(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
    domain: str,
    dir_built: Path | None,
    real_run: bool,
    dir_blogs: Path | None = None,
    workers: int = DEFAULT_PUBLISH_WORKERS,
    search_slug: str = "",
) -> PublishReport:
    if dir_built is None:
        dir_built = path_enum.dir_tmp_blogs

    _validate_dir_built(dir_built)
    manifest = None
    if dir_blogs is not None:
        manifest = check_build_is_fresh(
            dir_built, dir_blogs, domain=domain, prefix=prefix, search_slug=search_slug
        )

    prefix = prefix.strip("/")
    workers = max(1, workers)

    logger.ruler(f"☁️  Publish to s3://{bucket}/{prefix}/ (real_run={real_run})")
    logger.info(f"📂 scanning {dir_built}")

    # Stage 1. One ListObjectsV2 pass for every remote key and ETag. The local
    # MD5s come from the build manifest (the build workers hashed each file as
    # they wrote it); without a manifest, a thread pool hashes them meanwhile.
    with ThreadPoolExecutor(max_workers=workers + 1) as ex:
        remote_future = ex.submit(_fetch_remote_etag_map, s3_client, bucket, prefix)
        if manifest is not None and manifest.objects:
            locals_ = _local_files_from_manifest(dir_built, manifest)
            how = "MD5 from the build manifest"
        else:
            locals_ = list(ex.map(_hash_local_file, _iter_local_files(dir_built)))
            how = f"MD5 hashed with {workers} threads"
        remote_etags = remote_future.result()
    logger.info(
        f"☁️  remote objects: {len(remote_etags)}, local files: {len(locals_)} ({how})"
    )

    # Stage 2, main thread only: compare against the ETag map, in sorted key
    # order, so two runs give identical reports.
    uploaded: list[PublishedObject] = []
    skipped: list[SkippedObject] = []
    digests: dict[str, bytes] = {}
    sources: dict[str, str] = {}
    for local in locals_:
        result = _plan_one_file(local, dir_built, prefix, domain, remote_etags)
        if isinstance(result, SkippedObject):
            skipped.append(result)
        else:
            uploaded.append(result)
            digests[result.s3_key] = local.md5_digest
            sources[result.s3_key] = local.source

    # Stage 3, concurrent: PutObject the planned uploads. Progress is logged
    # as each one finishes, so its order varies; the first failure is
    # re-raised here.
    if real_run and uploaded:
        logger.info(f"⬆️  uploading {len(uploaded)} files with {workers} threads")
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = [
                ex.submit(
                    _put_one_file,
                    obj,
                    digests[obj.s3_key],
                    s3_client,
                    bucket,
                    dir_built,
                )
                for obj in uploaded
            ]
            for i, future in enumerate(as_completed(futures), start=1):
                obj = future.result()
                logger.info(
                    mask_search_slug(
                        f"  ⬆️  [{i}/{len(uploaded)}] {obj.s3_url}", search_slug
                    )
                )

    # The full search page URL, on a real run only (see _log_summary).
    search_url = ""
    if real_run and search_slug and (dir_built / search_slug).is_dir():
        search_url = _key_to_url(
            domain, f"{prefix}/{search_slug}/{INDEX_HTML_FILENAME}"
        )
    _log_summary(
        uploaded, skipped, sources, dir_built, real_run, search_slug, search_url
    )

    return PublishReport(
        bucket=bucket,
        prefix=prefix,
        real_run=real_run,
        uploaded=uploaded,
        skipped=skipped,
    )


# Detect whether a build really ran locally: at least one <blog_id>/index.html.
# Zero → refuse.
def _count_local_index_html(dir_built: Path) -> int:
    return sum(1 for _ in dir_built.rglob("index.html"))


class UnsafeDeleteError(RuntimeError):
    """Deleting the orphans now could take down a page that should stay live."""


def _blog_id_of_key(key: str, prefix: str) -> str:
    """``<prefix>/<blog_id>/<file>`` -> ``<blog_id>``."""
    return key[len(prefix) + 1 :].split("/", 1)[0]


def _find_kept_blog_ids(dir_blogs: Path, blog_ids: set[str]) -> dict[str, list[Path]]:
    """
    Which of ``blog_ids`` still appear in the raw text of a README under
    ``dir_blogs`` that is not a draft: its front matter, its local link line,
    or a subgroup's 文章目录.
    """
    found: dict[str, list[Path]] = {}
    for readme in sorted(dir_blogs.rglob("README.md")):
        text = readme.read_text(encoding="utf-8")
        hits = [bid for bid in blog_ids if bid in text]
        if not hits or parse_blog(text).metadata.is_draft:
            continue
        for bid in hits:
            found.setdefault(bid, []).append(readme)
    return found


class BuildArtifactsMissingError(RuntimeError):
    """Raised by ``delete_r2_orphans`` when no local ``index.html`` exists.

    A separate class lets the CLI catch it and print a prominent message
    (emoji + text) instead of treating it as a plain ``RuntimeError``.
    """


def _list_remote_keys(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
) -> list[str]:
    """List every key under ``<bucket>/<prefix>/``, page by page. The trailing
    slash in ``<prefix>/`` is required, otherwise sibling prefixes such as
    ``<prefix>-backup/`` would match too."""
    paginator = s3_client.get_paginator("list_objects_v2")
    keys: list[str] = []
    for page in paginator.paginate(Bucket=bucket, Prefix=f"{prefix}/"):
        for obj in page.get("Contents", []):
            keys.append(obj["Key"])
    return keys


def delete_r2_orphans(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
    domain: str,
    dir_built: Path | None = None,
    real_run: bool = False,
    verbose: bool = False,
    dir_blogs: Path | None = None,
    search_slug: str = "",
) -> DeleteReport:
    """
    Compare ``dir_built`` with the remote ``s3://<bucket>/<prefix>/``, list
    objects that exist remotely but not locally as orphans, and delete them in
    batches when ``real_run=True``.

    **Safety guard**: zero local ``index.html`` files → raise
    :class:`BuildArtifactsMissingError`, preventing the accident of wiping the
    whole bucket because the build never ran or the workspace was cleared.

    :param s3_client: an authenticated boto3 S3 client.
    :param bucket: R2 bucket name.
    :param prefix: prefix inside the bucket.
    :param domain: public domain, only used to log full URLs.
    :param dir_built: local build output root, defaults to
        :attr:`PathEnum.dir_tmp_blogs`.
    :param real_run: defaults to False, i.e. dry-run. Only True deletes.
    :param verbose: defaults to False (silent). True logs each key.
    :param search_slug: the search page slug in the config (``""`` for none),
        checked against the build manifest together with ``dir_blogs``. After
        a slug change and a rebuild, the old search page is an orphan.

    :returns: :class:`DeleteReport`.

    :raises FileNotFoundError: ``dir_built`` does not exist.
    :raises NotADirectoryError: ``dir_built`` is not a directory.
    :raises BuildArtifactsMissingError: no ``index.html`` under ``dir_built``.
    :raises ~.build_manifest.StaleBuildError: given ``dir_blogs``, the build
        does not match it or the config.
    :raises UnsafeDeleteError: given ``dir_blogs``, the last build skipped a
        page, or an orphan's ``blog_id`` is still in a README that is not a
        draft.
    """
    with logger.disabled(disable=not verbose):
        return _delete_r2_orphans_impl(
            s3_client=s3_client,
            bucket=bucket,
            prefix=prefix,
            domain=domain,
            dir_built=dir_built,
            real_run=real_run,
            dir_blogs=dir_blogs,
            search_slug=search_slug,
        )


def _delete_r2_orphans_impl(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
    domain: str,
    dir_built: Path | None,
    real_run: bool,
    dir_blogs: Path | None = None,
    search_slug: str = "",
) -> DeleteReport:
    if dir_built is None:
        dir_built = path_enum.dir_tmp_blogs

    _validate_dir_built(dir_built)
    if dir_blogs is not None:
        manifest = check_build_is_fresh(
            dir_built, dir_blogs, domain=domain, prefix=prefix, search_slug=search_slug
        )
        if manifest.skipped:
            raise UnsafeDeleteError(
                "🚨 The last build skipped pages with a bad blog_id, so their "
                "objects on R2 would look like orphans. Fix them first "
                "(`ulblog check blogs`), rebuild, then retry:\n  "
                + "\n  ".join(manifest.skipped)
            )

    if _count_local_index_html(dir_built) == 0:
        raise BuildArtifactsMissingError(
            f"🚨 No `index.html` found under {dir_built}. "
            f"Build artifacts appear to be missing, which usually means "
            f"`ulblog build --real-run` has not been run yet. "
            f"Refusing to compute / delete orphans, because an empty local "
            f"snapshot would mark every remote object as an orphan and "
            f"wipe the bucket. "
            f"Run build first, then retry."
        )

    prefix = prefix.strip("/")
    logger.ruler(
        f"🗑️  Delete R2 orphans under s3://{bucket}/{prefix}/ (real_run={real_run})"
    )

    local_keys: set[str] = set()
    for local_path in _iter_local_files(dir_built):
        local_keys.add(_build_s3_key(local_path, dir_built, prefix))
    logger.info(f"📂 local keys: {len(local_keys)}")

    remote_keys = _list_remote_keys(s3_client, bucket, prefix)
    logger.info(f"☁️  remote keys: {len(remote_keys)}")

    # Shared vendor files are never orphans (see the module docstring).
    vendor_prefix = f"{prefix}/{VENDOR_DIRNAME}/"
    orphans = sorted(
        k for k in set(remote_keys) - local_keys if not k.startswith(vendor_prefix)
    )
    logger.info(f"🔍 orphans: {len(orphans)}")
    if dir_blogs is not None:
        kept = _find_kept_blog_ids(
            dir_blogs, {_blog_id_of_key(k, prefix) for k in orphans}
        )
        if kept:
            lines = [
                f"  {bid}: " + ", ".join(str(p) for p in paths)
                for bid, paths in sorted(kept.items())
            ]
            raise UnsafeDeleteError(
                "🚨 These orphans still appear in a README that is not a draft. "
                "Run `mise run ulblog-build-real-run` (it refreshes 文章目录), "
                "or set `draft: true` to take a post down on purpose:\n"
                + "\n".join(lines)
            )
    for k in orphans:
        logger.info(f"  {'🗑️ ' if real_run else '📝'} {_key_to_url(domain, k)}")

    deleted: list[str] = []
    if real_run and orphans:
        for i in range(0, len(orphans), 1000):
            batch = orphans[i : i + 1000]
            s3_client.delete_objects(
                Bucket=bucket,
                Delete={"Objects": [{"Key": k} for k in batch]},
            )
            deleted.extend(batch)

    logger.info(f"🎉 done: orphans={len(orphans)}, deleted={len(deleted)}")

    return DeleteReport(
        bucket=bucket,
        prefix=prefix,
        real_run=real_run,
        orphans=orphans,
        deleted=deleted,
    )

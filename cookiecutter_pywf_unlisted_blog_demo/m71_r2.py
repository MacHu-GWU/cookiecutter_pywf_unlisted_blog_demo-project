# -*- coding: utf-8 -*-

"""
Thin Cloudflare R2 (S3 API) helpers: list, put, delete, content types.

Layer: L7 cloud I/O. I/O: Cloudflare R2.

Every function takes an authenticated boto3 S3 client (the CLI builds it from
the config; tests use moto). The publishing logic, its guards and its reports
live in :mod:`.m72_publisher`.
"""

from __future__ import annotations

import typing as T

import base64
import mimetypes
from pathlib import Path

if T.TYPE_CHECKING:  # pragma: no cover
    from mypy_boto3_s3.client import S3Client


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

#: Cache header for the versioned vendor file: its bytes never change under one
#: path, so browsers and Cloudflare may keep it for a year without revalidating.
IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"

# DeleteObjects accepts at most 1000 keys per request.
_DELETE_BATCH_SIZE = 1000


def guess_content_type(path: Path) -> str:
    """
    ``Content-Type`` for an upload: an explicit map for the types the site
    serves (``.html``, ``.md`` as ``text/markdown``, images, ``.js``), then the
    :mod:`mimetypes` guess, then ``application/octet-stream``.
    """
    suffix = path.suffix.lower()
    if suffix in _EXPLICIT_CONTENT_TYPES:
        return _EXPLICIT_CONTENT_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def list_remote_etags(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
) -> dict[str, str]:
    """
    The key and ETag (quotes stripped) of every object under
    ``<bucket>/<prefix>/``, in one ListObjectsV2 pass, as ``{key: etag}``.

    The paginator handles the 1000-per-page paging. One listing replaces a
    ``HeadObject`` per key: for a few hundred objects, tens of seconds become
    sub-second. The keys alone are ``list(result)``.

    The trailing ``/`` in ``<prefix>/`` is required, otherwise sibling
    prefixes (e.g. ``<prefix>-backup/``) would match too.
    """
    result: dict[str, str] = {}
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=f"{prefix}/"):
        for obj in page.get("Contents", []):
            result[obj["Key"]] = obj["ETag"].strip('"')
    return result


def put_object_with_md5(
    s3_client: "S3Client",
    bucket: str,
    key: str,
    body: bytes,
    md5_hex: str,
    content_type: str,
    cache_control: str | None = None,
) -> None:
    """
    One single-part PutObject with ``Content-Type`` and ``ContentMD5``.

    ``md5_hex`` is the digest the caller expects; R2 rejects a body that does
    not match it, so a file changed after it was hashed is never uploaded
    unchecked.
    """
    extra: dict[str, str] = {}
    if cache_control is not None:
        extra["CacheControl"] = cache_control
    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=body,
        ContentType=content_type,
        ContentMD5=base64.b64encode(bytes.fromhex(md5_hex)).decode("ascii"),
        **extra,
    )


def delete_keys(
    s3_client: "S3Client",
    bucket: str,
    keys: list[str],
) -> list[str]:
    """Delete ``keys`` in batches of 1000; returns the keys sent for deletion."""
    deleted: list[str] = []
    for i in range(0, len(keys), _DELETE_BATCH_SIZE):
        batch = keys[i : i + _DELETE_BATCH_SIZE]
        s3_client.delete_objects(
            Bucket=bucket,
            Delete={"Objects": [{"Key": k} for k in batch]},
        )
        deleted.extend(batch)
    return deleted

# -*- coding: utf-8 -*-

"""
博客发布管线: 把 ``tmp/blogs/`` 的本地产物同步到 Cloudflare R2 (走 S3 协议).

输入: :attr:`cookiecutter_pywf_unlisted_blog_demo.paths.PathEnum.dir_tmp_blogs` 下由 :mod:`.builder`
渲染好的 ``<blog_id>/index.html`` 加同目录图片副本. 整个目录结构一比一对应
R2 bucket 的 ``<prefix>/`` 前缀.

输出: 对 R2 bucket 的一连串 ``PutObject`` 调用. :func:`publish_all_blogs`
**只上传**, 不删除任何 R2 对象; 删除孤儿走独立的 :func:`delete_r2_orphans`.

设计与约束 (与 ``docs/blog-publishing-system-design.md`` 第 9, 11 节对齐):

- ``real_run`` 语义: 默认 ``False`` 表示 dry-run (只汇报不动手). 想真上传/真删
  必须显式传 ``real_run=True``. 这跟设计文档"危险动作必须显式 opt-in"对齐.
- 上传幂等: 已经在 R2 上且 MD5 与本地一致的对象跳过, 节省 PUT 请求与时间.
  比较方式是本地文件 MD5 与 R2 对象 ETag (单段上传时 ETag 就是 MD5 hex).
- ``put_object`` API 永远走单段上传 (不像 ``upload_file`` 会按 8 MB 阈值切片),
  因此 ETag 必然等于 file MD5. 我们的文件远 < multipart 阈值, 但仍然在传上去
  之前显式检查文件大小, 超过 ``_MAX_OBJECT_BYTES`` 直接 fail-fast.
- 上传时同时传 ``ContentMD5`` header, 让 R2 服务端校验请求体完整性, 校验失败
  会被服务端拒, 等于多一道闸防止网络损坏.
- ``Content-Type`` 显式设置: ``.html`` → ``text/html``, 图片按扩展名映射;
  其他扩展名走 :mod:`mimetypes` 的猜测, 兜底 ``application/octet-stream``.
- 上传顺序按 key 字母序, 让两次相同输入的 PublishReport 完全一致, 方便 diff.
"""

from __future__ import annotations

import typing as T
import base64
import dataclasses
import hashlib
import mimetypes
from pathlib import Path

from .constants import ALLOWED_PUBLIC_FILE_EXTS
from .logger import logger
from .paths import path_enum

if T.TYPE_CHECKING:  # pragma: no cover
    from mypy_boto3_s3.client import S3Client


# Publisher 接受的扩展名: 跟 :data:`cookiecutter_pywf_unlisted_blog_demo.constants.ALLOWED_PUBLIC_FILE_EXTS`
# 一致. 任何不在白名单内的文件 (例如 ``.DS_Store`` / ``Thumbs.db`` / 临时文件)
# 一律不上传, 即使误进了 ``tmp/blogs/`` 也不会污染 R2.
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
}

# 单段 PutObject 的硬上限. AWS / R2 实际允许 5 GB, 但博客场景任何 > 5 MB 的对象
# 都是异常信号 (没压缩的图 / 误塞视频). 直接 fail-fast 让作者去看为什么.
_MAX_OBJECT_BYTES = 5 * 1024 * 1024


def _guess_content_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in _EXPLICIT_CONTENT_TYPES:
        return _EXPLICIT_CONTENT_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def _md5_digest(data: bytes) -> bytes:
    return hashlib.md5(data).digest()


def _md5_hex(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


# 三种动作: 远端不存在 → 新建; 远端 ETag 不匹配 → 更新; 匹配 → 跳过 (在
# SkippedObject 里另算). 用 str 而不是 Enum 是为了让 JSON 报告里直接出字符串,
# 上游 / AI 不用再 import 枚举.
PUBLISH_ACTION_CREATE = "create"
PUBLISH_ACTION_UPDATE = "update"


@dataclasses.dataclass(frozen=True)
class PublishedObject:
    """一次成功 (或 dry-run 时"将上传") 的本地路径 + 远端 key + 公开 URL 对照."""

    # fmt: off
    local_path: Path
    s3_key: str
    s3_url: str  # 完整公开 URL, 形如 https://<domain>/<s3_key>
    size: int
    content_type: str
    action: str  # PUBLISH_ACTION_CREATE 或 PUBLISH_ACTION_UPDATE
    # fmt: on


@dataclasses.dataclass(frozen=True)
class SkippedObject:
    """因为远端已存在且 MD5 一致而跳过的对象."""

    # fmt: off
    local_path: Path
    s3_key: str
    s3_url: str
    etag: str
    # fmt: on


@dataclasses.dataclass(frozen=True)
class PublishReport:
    """:func:`publish_all_blogs` 的返回值, 给 CLI / 测试做汇报和断言用."""

    # fmt: off
    bucket: str
    prefix: str
    real_run: bool
    uploaded: list[PublishedObject]
    skipped: list[SkippedObject]
    # fmt: on


@dataclasses.dataclass(frozen=True)
class DeleteReport:
    """:func:`delete_r2_orphans` 的返回值."""

    # fmt: off
    bucket: str
    prefix: str
    real_run: bool
    orphans: list[str]
    deleted: list[str]
    # fmt: on


def _iter_local_files(dir_built: Path) -> T.Iterator[Path]:
    """
    列出 ``dir_built`` 下"应当上传"的文件, 排序后 yield.

    **严格过滤**, 两层不变式:

    1. **目录布局** — 只接受 ``dir_built/<blog_id>/<filename>`` 恰好两层:

       - 直接放在 ``dir_built/`` 根下的文件 (典型例子 ``.DS_Store``) → 忽略.
       - ``<blog_id>/`` 内再嵌套的子目录 → 忽略 (当前产物模型没有, 出现就是异常).

    2. **扩展名白名单** — 后缀 (大小写不敏感) 必须在 :data:`_ALLOWED_OBJECT_EXTS`
       内. 即使路径在 ``<blog_id>/`` 下, 后缀不对的 (``.DS_Store`` 在子目录里
       也一样) 全部被挡掉. 这避免任何 platform 杂项 / 临时文件意外上线.
    """
    for blog_dir in sorted(p for p in dir_built.iterdir() if p.is_dir()):
        for entry in sorted(blog_dir.iterdir()):
            if entry.is_file() and entry.suffix.lower() in _ALLOWED_OBJECT_EXTS:
                yield entry


def _build_s3_key(local_path: Path, dir_built: Path, prefix: str) -> str:
    rel = local_path.relative_to(dir_built).as_posix()
    return f"{prefix.strip('/')}/{rel}"


def _key_to_url(domain: str, key: str) -> str:
    """把 R2 bucket key 拼成对外公开 URL (供日志 / 报告打印用)."""
    return f"https://{domain.strip('/')}/{key.lstrip('/')}"


def _fetch_remote_etag_map(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
) -> dict[str, str]:
    """
    一次性拉 ``<bucket>/<prefix>/`` 下所有对象的 key + ETag (去引号), 构成
    ``{key: etag}`` 映射.

    用 ListObjectsV2 (paginator 透明处理 1000/页分页), 比逐 key ``HeadObject``
    省 N-1 次往返. 几百对象规模下从"几十秒"降到"亚秒". ETag 这一段元数据
    ListObjectsV2 默认就返, 不用额外 metadata 参数.

    注: ``<prefix>/`` 末尾的 ``/`` 是必需的, 否则会匹配到兄弟前缀
    (例如 ``<prefix>-backup/``).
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
            f"(did you run `ubdemo build --real-run` first?)"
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
) -> PublishReport:
    """
    把 ``dir_built`` 下所有文件同步到 ``s3://<bucket>/<prefix>/``.

    工作流:

    1. 递归扫 ``dir_built`` 下所有文件, key 按 ``<prefix>/<相对路径>`` 拼.
    2. 一次 ListObjectsV2 拉远端所有 ETag, 后续比对走内存查表, 不发 HEAD.
    3. 远端 ETag 命中本地 MD5 → skipped; 不存在 → create; 不匹配 → update.
    4. 若 ``real_run=True``, create/update 走 PutObject (带 ``Content-Type`` 和
       ``ContentMD5``). 若 ``real_run=False`` (默认), 不发任何写请求.

    本函数**不删除** R2 上的任何对象 — 删除走 :func:`delete_r2_orphans`.

    :param s3_client: 一个已经鉴权的 boto3 S3 client.
    :param bucket: R2 bucket 名, 例如 ``ubdemo-seed-bucket``.
    :param prefix: bucket 内的前缀. 两端的 ``/`` 都会被剥掉.
    :param domain: 公开域名, e.g. ``ubdemo-blogs.example.com``.
        仅用于日志和报告里展示完整 URL, 不影响实际上传位置.
    :param dir_built: 本地产物根目录, 默认 :attr:`PathEnum.dir_tmp_blogs`.
    :param real_run: 默认 ``False`` 即 dry-run. ``True`` 才真上传.
    :param verbose: 默认 ``False`` 静默. ``True`` 时逐文件打印中间过程.

    :returns: :class:`PublishReport`.

    :raises FileNotFoundError / NotADirectoryError / ValueError: 见上.
    """
    with logger.disabled(disable=not verbose):
        return _publish_all_blogs_impl(
            s3_client=s3_client,
            bucket=bucket,
            prefix=prefix,
            domain=domain,
            dir_built=dir_built,
            real_run=real_run,
        )


def _validate_file_size(local_path: Path, size: int) -> None:
    """单文件大小检查. 超过阈值立即 fail-fast."""
    if size > _MAX_OBJECT_BYTES:
        raise ValueError(
            f"object too large for single-part PUT: {local_path} "
            f"is {size} bytes (limit {_MAX_OBJECT_BYTES}). "
            f"This guard exists because multipart uploads break the "
            f"`ETag == MD5` invariant we rely on for idempotent sync."
        )


def _sync_one_file(
    local_path: Path,
    dir_built: Path,
    prefix: str,
    domain: str,
    remote_etags: dict[str, str],
    s3_client: "S3Client | None",
    bucket: str,
    real_run: bool,
) -> SkippedObject | PublishedObject:
    """对比本地文件与远端 ETag, 决定 skip / create / update.

    ``real_run=True`` 且非 skip 时执行 PutObject.
    返回 SkippedObject (ETag 命中) 或 PublishedObject (新建/更新).
    """
    size = local_path.stat().st_size
    _validate_file_size(local_path, size)

    key = _build_s3_key(local_path, dir_built, prefix)
    url = _key_to_url(domain, key)
    data = local_path.read_bytes()
    local_md5_digest = _md5_digest(data)
    local_md5_hex = local_md5_digest.hex()

    remote_etag = remote_etags.get(key)

    # ETag 命中 → skip
    if remote_etag == local_md5_hex:
        logger.info(f"  🔵 {url}  (skip, etag match)")
        return SkippedObject(
            local_path=local_path, s3_key=key, s3_url=url, etag=remote_etag
        )

    # create / update
    action = PUBLISH_ACTION_CREATE if remote_etag is None else PUBLISH_ACTION_UPDATE
    emoji = "🟢" if action == PUBLISH_ACTION_CREATE else "🟡"
    content_type = _guess_content_type(local_path)

    if real_run:
        s3_client.put_object(
            Bucket=bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            ContentMD5=base64.b64encode(local_md5_digest).decode("ascii"),
        )
        logger.info(f"  {emoji} {url}  ({action}, {size}B, {content_type})")
    else:
        logger.info(f"  {emoji} {url}  (would {action}, {size}B, {content_type})")

    return PublishedObject(
        local_path=local_path,
        s3_key=key,
        s3_url=url,
        size=size,
        content_type=content_type,
        action=action,
    )


def _publish_all_blogs_impl(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
    domain: str,
    dir_built: Path | None,
    real_run: bool,
) -> PublishReport:
    if dir_built is None:
        dir_built = path_enum.dir_tmp_blogs

    _validate_dir_built(dir_built)

    prefix = prefix.strip("/")
    uploaded: list[PublishedObject] = []
    skipped: list[SkippedObject] = []

    logger.ruler(f"☁️  Publish to s3://{bucket}/{prefix}/ (real_run={real_run})")
    logger.info(f"📂 scanning {dir_built}")

    remote_etags = _fetch_remote_etag_map(s3_client, bucket, prefix)
    logger.info(f"☁️  remote objects: {len(remote_etags)} (one ListObjectsV2 call)")

    for local_path in _iter_local_files(dir_built):
        result = _sync_one_file(
            local_path,
            dir_built,
            prefix,
            domain,
            remote_etags,
            s3_client,
            bucket,
            real_run,
        )
        if isinstance(result, SkippedObject):
            skipped.append(result)
        else:
            uploaded.append(result)

    created = sum(1 for u in uploaded if u.action == PUBLISH_ACTION_CREATE)
    updated = sum(1 for u in uploaded if u.action == PUBLISH_ACTION_UPDATE)
    logger.info(
        f"🎉 done: 🟢 create={created}, 🟡 update={updated}, 🔵 skip={len(skipped)}"
    )

    return PublishReport(
        bucket=bucket,
        prefix=prefix,
        real_run=real_run,
        uploaded=uploaded,
        skipped=skipped,
    )


# 检测本地"build 是否真的跑过": 至少有一个 <blog_id>/index.html. 0 个 → 拒绝.
def _count_local_index_html(dir_built: Path) -> int:
    return sum(1 for _ in dir_built.rglob("index.html"))


class BuildArtifactsMissingError(RuntimeError):
    """``delete_r2_orphans`` 检测到本地无任何 ``index.html`` 时抛.

    分离一个类是为了让 CLI 在 ``except`` 时能特别醒目地打印 (emoji + 文字)
    而不是当普通 ``RuntimeError`` 处理.
    """


def _list_remote_keys(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
) -> list[str]:
    """分页列出 ``<bucket>/<prefix>/`` 下所有 key. ``<prefix>/`` 末尾的斜杠是
    必需的, 否则会匹配到 ``<prefix>-backup/`` 这种兄弟前缀."""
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
) -> DeleteReport:
    """
    比对 ``dir_built`` 与远端 ``s3://<bucket>/<prefix>/``, 把远端有 / 本地没有
    的对象列为孤儿; ``real_run=True`` 时批量删除.

    **安全护栏**: 本地 0 个 ``index.html`` → 抛 :class:`BuildArtifactsMissingError`,
    挡掉"build 没跑过 / 工作区被清空"导致误删整个 bucket 的事故.

    :param s3_client: 一个已经鉴权的 boto3 S3 client.
    :param bucket: R2 bucket 名.
    :param prefix: bucket 内的前缀.
    :param domain: 公开域名, 仅用于日志打印完整 URL.
    :param dir_built: 本地产物根目录, 默认 :attr:`PathEnum.dir_tmp_blogs`.
    :param real_run: 默认 False 即 dry-run. True 才真删.
    :param verbose: 默认 False 静默. True 时逐 key 打印.

    :returns: :class:`DeleteReport`.

    :raises FileNotFoundError / NotADirectoryError / BuildArtifactsMissingError: 见上.
    """
    with logger.disabled(disable=not verbose):
        return _delete_r2_orphans_impl(
            s3_client=s3_client,
            bucket=bucket,
            prefix=prefix,
            domain=domain,
            dir_built=dir_built,
            real_run=real_run,
        )


def _delete_r2_orphans_impl(
    s3_client: "S3Client",
    bucket: str,
    prefix: str,
    domain: str,
    dir_built: Path | None,
    real_run: bool,
) -> DeleteReport:
    if dir_built is None:
        dir_built = path_enum.dir_tmp_blogs

    _validate_dir_built(dir_built)

    if _count_local_index_html(dir_built) == 0:
        raise BuildArtifactsMissingError(
            f"🚨 No `index.html` found under {dir_built}. "
            f"Build artifacts appear to be missing, which usually means "
            f"`ubdemo build --real-run` has not been run yet. "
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

    orphans = sorted(set(remote_keys) - local_keys)
    logger.info(f"🔍 orphans: {len(orphans)}")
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

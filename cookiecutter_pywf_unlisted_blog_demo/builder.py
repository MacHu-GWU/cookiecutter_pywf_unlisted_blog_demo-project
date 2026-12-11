# -*- coding: utf-8 -*-

"""
博客构建管线: 把 ``blogs/`` 下的 markdown 源材料镜像成 R2 bucket 的产物布局.

基于三层模型 (Group / SubGroup / Blog) 和 :mod:`.scanner` 结构化扫描.
构建 Blog 层级和 SubGroup 层级 (两者都有 blog_id 时均参与 build).

输出: :attr:`cookiecutter_pywf_unlisted_blog_demo.paths.PathEnum.dir_tmp_blogs` 下每篇博客一个
``<blog_id>/`` 子目录, 内含一份 ``index.html`` 加上 markdown 源文件**同目录**
的所有图片副本 (``.png / .jpg / .jpeg / .gif / .webp / .svg``).

整个 ``dir_tmp_blogs`` 一比一对应 R2 bucket 的前缀, 后续直接 ``publish``
上去即可.

构建准则只检查一件事: ``blog_id`` 字段必须 VALID. 其他字段 (主题 /
H1 / 链接 / 作者 / 更新时间) 是否合规跟构建无关.

设计与约束 (与 ``docs/blog-publishing-system-design.md`` 第 5, 6, 9 节对齐):

- ``real_run=True`` 时清空 ``dir_tmp_blogs`` 再重建, 避免产物里残留上一次的孤儿.
  dry-run 不动产物目录, 只跑校验 + 列出"将渲染"的文件.
- 重复 ``blog_id`` 永远 **fail-fast** 抛 ``ValueError`` (设计 §6 的硬契约, 无视
  ``skip_invalid``).
- 没有 VALID ``blog_id`` 的文件按 ``skip_invalid`` 处理 (默认 True 静默跳过,
  False 直接 fail-fast). 跑 ``repair-blog-ids --real-run`` 给它们补 ID 即可.
- 渲染是 CPU 密集 (Markdown parse + Pygments 高亮), 多文件时走
  ``ProcessPoolExecutor`` 并行; ``workers=1`` 强制串行调试.
- ``verbose=True`` 时全程用 :mod:`.logger` 打印中间过程 (扫描 / 跳过 / 渲染);
  默认 False 静默.
"""

from __future__ import annotations

import dataclasses
import os
import shutil
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

from .constants import COPYABLE_SOURCE_EXTS
from .constants import PUBLIC_HTML_SUFFIX
from .logger import logger
from .models import DocField
from .models import FieldStatusEnum
from .paths import path_enum
from .renderer import render_markdown_to_html
from .scanner import list_blogs


# 跟随 markdown 源文件一起被拷贝到产物 ``<blog_id>/`` 目录的扩展名.
# 大小写不敏感; 设计文档 §7 明确不做格式转换 / 压缩 / 重命名, 原样搬运.
# 这套集合是 :mod:`.publisher` 的 :data:`ALLOWED_PUBLIC_FILE_EXTS` 去掉 ``.html``
# 之后的部分, 让"builder 复制 ↔ publisher 上传"两边的接受集合不会出现错配 (否则
# 一旦放出 ``.jpeg`` 进源目录, build 拷过去, publish 又挡下, 产生哑链).
# ``.html`` 不走扩展名而走文件名后缀约定, 见 :func:`is_copyable_asset`.
_COPYABLE_EXTS = COPYABLE_SOURCE_EXTS


def is_copyable_asset(path: Path) -> bool:
    """
    判断博客源目录下的一个文件该不该被搬到产物目录.

    两条独立的通道:

    1. 扩展名落在 :data:`_COPYABLE_EXTS` 内 (图片与 ``.py`` 附件), 大小写不敏感.
    2. 文件名以 :data:`PUBLIC_HTML_SUFFIX` 结尾的手写 HTML 附页.

    其余一律不搬. 特别地, 不带该后缀的 ``.html`` 会被挡在外面 — 那通常是本地
    预览产物或网页快照, 不是作者想发布的东西.
    """
    if path.suffix.lower() == ".html":
        return path.name.lower().endswith(PUBLIC_HTML_SUFFIX)
    return path.suffix.lower() in _COPYABLE_EXTS


@dataclasses.dataclass(frozen=True)
class BuiltBlog:
    """成功构建 (或 dry-run "将构建") 一篇博客后产出的记录."""

    # fmt: off
    md_path: Path
    blog_id: str
    out_dir: Path
    # fmt: on


@dataclasses.dataclass(frozen=True)
class SkippedBlog:
    """被 ``skip_invalid=True`` 静默跳过的 ``.md`` 文件 + 跳过原因."""

    # fmt: off
    md_path: Path
    reason: str
    # fmt: on


@dataclasses.dataclass(frozen=True)
class BuildReport:
    """:func:`build_all_blogs` 的返回值, 给上层 (CLI / 测试) 做汇报和断言用."""

    # fmt: off
    built: list[BuiltBlog]
    skipped: list[SkippedBlog]
    # fmt: on


def build_one_blog(md_path: Path, blog_id: str, dir_built_root: Path) -> BuiltBlog:
    """
    渲染单篇博客并把 HTML 与图片落到产物目录.

    这是 :func:`build_all_blogs` 在 worker 进程里调用的函数, 已经假定:

    - ``md_path`` 是可构建博客 (调用方已用 :func:`_classify_md` 校验过).
    - ``blog_id`` 与 frontmatter 一致 (调用方已抽出且做过去重).
    - ``dir_built_root`` 已存在.

    产物布局: ``dir_built_root / blog_id / index.html`` 加上 markdown 同目录下
    所有资源文件的拷贝 (图片, ``.py`` 附件, 以及 ``-viz.html`` 手写附页; 判定
    规则见 :func:`is_copyable_asset`, 文件名保持不变).
    """
    content = md_path.read_text(encoding="utf-8")
    html = render_markdown_to_html(content)

    dir_blog_out = dir_built_root / blog_id
    dir_blog_out.mkdir(parents=True, exist_ok=True)
    (dir_blog_out / "index.html").write_text(html, encoding="utf-8")

    for entry in md_path.parent.iterdir():
        if entry.is_file() and is_copyable_asset(entry):
            shutil.copy2(entry, dir_blog_out / entry.name)

    return BuiltBlog(md_path=md_path, blog_id=blog_id, out_dir=dir_blog_out)


def build_all_blogs(
    dir_blogs: Path | None = None,
    dir_built: Path | None = None,
    workers: int | None = None,
    skip_invalid: bool = True,
    real_run: bool = False,
    verbose: bool = False,
) -> BuildReport:
    """
    扫描 ``dir_blogs`` 下所有 ``.md`` 文件, 并行渲染, 输出到 ``dir_built``.

    流程: 清空产物目录 (仅 real_run) → 扫描所有 ``.md`` → 用 :func:`_classify_md`
    判定可否构建 → 重复 ``blog_id`` fail-fast → 并行渲染 (仅 real_run).

    :param dir_blogs: 源目录, 默认 :attr:`PathEnum.dir_blogs`.
    :param dir_built: 产物目录, 默认 :attr:`PathEnum.dir_tmp_blogs`. ``real_run=True``
        时会被清空; dry-run 不动它.
    :param workers: worker 进程数, ``None`` 取 ``os.cpu_count()``, ``1`` 强制串行.
    :param skip_invalid: 默认 ``True``, 不可构建 ``.md`` 静默跳过. ``False`` 时
        遇到第一个不可构建文件直接抛 ``ValueError``.
    :param real_run: 默认 ``False`` 即 dry-run, 只跑校验不写产物. ``True`` 才真清
        + 渲染.
    :param verbose: 默认 ``False`` 静默. ``True`` 时打印中间过程 (扫描 / 跳过 /
        渲染) 到 :mod:`.logger`.

    :returns: :class:`BuildReport`, 含成功列表与跳过列表.

    :raises ValueError: 重复 ``blog_id``, 或 ``skip_invalid=False`` 且有不可构建文件.
    """
    with logger.disabled(disable=not verbose):
        return _build_all_blogs_impl(
            dir_blogs=dir_blogs,
            dir_built=dir_built,
            workers=workers,
            skip_invalid=skip_invalid,
            real_run=real_run,
        )


def _classify_blogs(
    dir_blogs: Path,
    dir_built: Path,
    skip_invalid: bool,
) -> tuple[list[tuple[Path, str]], list[SkippedBlog]]:
    """扫描所有 Blog 目录, 按 blog_id 状态分成 可构建 / 跳过 两组.

    :returns: ``(valid, skipped)`` — valid 每项是 ``(md_path, blog_id)``.
    :raises ValueError: ``skip_invalid=False`` 且有不可构建文件时.
    """
    scan_result = list_blogs(dir_blogs=dir_blogs, valid_only=False)
    # 收集所有需要构建的 (path, blog_id_field): Blog 级别 + SubGroup 级别
    all_entries: list[tuple[str, DocField]] = []
    for _, _, blog in scan_result.flatten():
        all_entries.append((blog.path, blog.doc.metadata.blog_id))
    for g in scan_result.groups:
        for sg in g.subgroups:
            all_entries.append((sg.subgroup.path, sg.subgroup.doc.metadata.blog_id))
    logger.info(f"🔍 found {len(all_entries)} blog directories")

    valid: list[tuple[Path, str]] = []
    skipped: list[SkippedBlog] = []
    for entry_path, bid_field in all_entries:
        md_path = Path(entry_path) / "README.md"
        if bid_field.is_valid:
            valid.append((md_path, bid_field.value))
            logger.info(
                f"  ✅ {md_path}  →  🌐 {dir_built / bid_field.value / 'index.html'}"
            )
        else:
            if bid_field.status == FieldStatusEnum.MISSING:
                reason = (
                    "no `blog_id` in YAML frontmatter; "
                    "run `repair-blog-ids --real-run` to assign one"
                )
            else:
                reason = f"invalid blog_id {bid_field.raw!r}: {bid_field.error}"
            if skip_invalid:
                skipped.append(SkippedBlog(md_path=md_path, reason=reason))
                logger.info(f"  ⏭️  {md_path}: {reason}")
            else:
                raise ValueError(f"{md_path}: {reason}")
    return valid, skipped


def _check_duplicate_ids(valid: list[tuple[Path, str]]) -> None:
    """检查 blog_id 是否有重复, 有则 fail-fast 抛 ValueError."""
    by_id: dict[str, list[Path]] = {}
    for md_path, blog_id in valid:
        by_id.setdefault(blog_id, []).append(md_path)
    duplicates = {bid: ps for bid, ps in by_id.items() if len(ps) > 1}
    if duplicates:
        lines = ["duplicate blog_id detected:"]
        for bid, ps in duplicates.items():
            lines.append(f"  blog_id={bid!r}:")
            for p in ps:
                lines.append(f"    - {p}")
        raise ValueError("\n".join(lines))


def _render_blogs(
    valid: list[tuple[Path, str]],
    dir_built: Path,
    workers: int | None,
) -> list[BuiltBlog]:
    """并行 (或串行) 渲染所有可构建博客, 返回构建记录列表."""
    md_paths = [p for p, _ in valid]
    blog_ids = [bid for _, bid in valid]

    if workers is None:
        workers = os.cpu_count() or 1
    logger.info(f"🛠️  rendering {len(valid)} blogs with {workers} workers")

    if workers <= 1 or len(valid) <= 1:
        built = [
            build_one_blog(p, bid, dir_built) for p, bid in zip(md_paths, blog_ids)
        ]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            built = list(ex.map(build_one_blog, md_paths, blog_ids, repeat(dir_built)))

    for b in built:
        logger.info(f"  🖼️  {b.blog_id}  →  {b.out_dir}")
    return built


def _build_all_blogs_impl(
    dir_blogs: Path | None,
    dir_built: Path | None,
    workers: int | None,
    skip_invalid: bool,
    real_run: bool,
) -> BuildReport:
    if dir_blogs is None:
        dir_blogs = path_enum.dir_blogs
    if dir_built is None:
        dir_built = path_enum.dir_tmp_blogs

    logger.ruler(f"🏗️  Build all blogs (real_run={real_run})")
    logger.info(f"📂 scanning {dir_blogs}")

    # === 1. 清空产物目录 (仅 real_run) ===
    if real_run:
        if dir_built.exists():
            shutil.rmtree(dir_built)
        dir_built.mkdir(parents=True, exist_ok=True)
        logger.info(f"🧹 cleared {dir_built}")

    # === 2. 扫描 + 分类 ===
    valid, skipped = _classify_blogs(dir_blogs, dir_built, skip_invalid)

    # === 3. 重复 blog_id 检查 ===
    _check_duplicate_ids(valid)

    # === 4. 渲染 ===
    if not valid:
        logger.info("⚪ nothing buildable found")
        return BuildReport(built=[], skipped=skipped)

    if not real_run:
        built = [
            BuiltBlog(md_path=p, blog_id=bid, out_dir=dir_built / bid)
            for p, bid in valid
        ]
        logger.info(
            f"📝 dry-run: {len(built)} would be rendered, {len(skipped)} skipped"
        )
        return BuildReport(built=built, skipped=skipped)

    built = _render_blogs(valid, dir_built, workers)
    logger.info(f"🎉 done: built={len(built)}, skipped={len(skipped)}")
    return BuildReport(built=built, skipped=skipped)

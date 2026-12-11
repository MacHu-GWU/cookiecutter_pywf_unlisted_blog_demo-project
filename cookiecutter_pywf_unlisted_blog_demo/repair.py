# -*- coding: utf-8 -*-

"""
博客 ``blog_id`` 与 ``本文链接`` 字段的批量修复管线.

基于新的三层模型 (Group / SubGroup / Blog) 和 parser / emitter 重写.
修复范围: SubGroup + Blog 层级 (两者都有 ``blog_id`` 和 ``本文链接``).
Group 层级不参与 (无 metadata).

设计契约 (与 repair_old 一致):

- ``blog_id`` 一旦 VALID 就 **永不动** (设计 §6 "终身不变").
  只有 MISSING / INVALID 才会被分配新 ID.
  **Why:** blog_id 是外部公开 URL 的一部分, 一旦被搜索引擎收录或用户
  收藏, 改 ID 就意味着所有旧链接 404. 因此 VALID 的 ID 视为已承诺契约.
- 重复 ``blog_id`` **fail-fast** 抛 :class:`DuplicateBlogIdError`.
  **Why:** 两篇博客共享同一个 ID 意味着它们的公开 URL 冲突, 后上传的会
  覆盖前一个. 这是数据损坏, 必须在任何写操作之前立即中断.
- ``本文链接`` 总是按 ``build_blog_url(final_blog_id, domain, prefix)`` 推算,
  跟当前值不一致就更新.
- 写回走 emitter, head 区域被规范化, body 字节级保留.
"""

from __future__ import annotations

import dataclasses
import enum
from pathlib import Path

from .emitter import emit_blog
from .emitter import emit_subgroup
from .logger import logger
from .models import DocField
from .models import FieldStatusEnum
from .models import Link
from .parser import parse_blog
from .parser import parse_subgroup
from .paths import path_enum
from .scanner import is_valid_blog_dir
from .scanner import is_valid_group_dir
from .utils import build_blog_url
from .utils import new_blog_id

# 为什么是 10,000: blog_id 字符集 57 字符 × 16 位 ≈ 2.4×10^28 种组合.
# 即使已有数千个 ID, 每次随机碰撞概率 < 10^-24, 10,000 次重试在实践中
# 永远不会耗尽. 这个数字只是兜底, 防止 RNG 故障时死循环.
_MAX_ID_GENERATION_RETRIES = 10_000


class DocLevelEnum(str, enum.Enum):
    subgroup = "subgroup"
    blog = "blog"


# ============================================================================
# Report 数据结构
# ============================================================================


@dataclasses.dataclass(frozen=True)
class FieldChange:
    """单字段的 old -> new 变更. ``old`` 为 ``None`` 表示原本 MISSING."""

    # fmt: off
    old: str | None
    new: str
    # fmt: on


@dataclasses.dataclass(frozen=True)
class DocUpdate:
    """一个文档在 repair 中的变更."""

    # fmt: off
    path: Path
    level: DocLevelEnum
    blog_id: FieldChange | None
    link: FieldChange | None
    # fmt: on


@dataclasses.dataclass(frozen=True)
class RepairReport:
    """:func:`repair_blog_ids` 的返回值."""

    # fmt: off
    real_run: bool
    in_scope: int
    to_update: list[DocUpdate]
    # fmt: on

    def blog_id_generated_count(self) -> int:
        return sum(1 for u in self.to_update if u.blog_id is not None)

    def link_updated_count(self) -> int:
        return sum(1 for u in self.to_update if u.link is not None)


class DuplicateBlogIdError(ValueError):
    """两篇或更多文档共享同一个 VALID ``blog_id``."""


# ============================================================================
# 内部: 扫描 + 通用工具
# ============================================================================


@dataclasses.dataclass
class _ParsedDoc:
    """统一包装 SubGroup / Blog 的 parse 结果, 方便批量处理."""

    # fmt: off
    path: Path
    level: DocLevelEnum
    blog_id_field: DocField[str]
    link_field: DocField[Link]
    content: str  # 原始文件内容, 写回时重新 parse + emit
    # fmt: on


def _scan_docs(dir_blogs: Path) -> list[_ParsedDoc]:
    """扫描 dir_blogs, 返回所有 SubGroup + Blog 的 parse 结果."""
    results: list[_ParsedDoc] = []

    for group_dir in sorted(dir_blogs.iterdir()):
        if not is_valid_group_dir(group_dir):
            continue

        for sg_dir in sorted(group_dir.iterdir()):
            if not is_valid_group_dir(sg_dir):
                continue

            # SubGroup README
            sg_readme = sg_dir / "README.md"
            if sg_readme.is_file():
                content = sg_readme.read_text(encoding="utf-8")
                doc = parse_subgroup(content)
                results.append(
                    _ParsedDoc(
                        path=sg_readme,
                        level=DocLevelEnum.subgroup,
                        blog_id_field=doc.metadata.blog_id,
                        link_field=doc.prop.link,
                        content=content,
                    )
                )

            # Blog READMEs
            for blog_dir in sorted(sg_dir.iterdir()):
                if not is_valid_blog_dir(blog_dir):
                    continue
                blog_readme = blog_dir / "README.md"
                if blog_readme.is_file():
                    content = blog_readme.read_text(encoding="utf-8")
                    doc = parse_blog(content)
                    results.append(
                        _ParsedDoc(
                            path=blog_readme,
                            level=DocLevelEnum.blog,
                            blog_id_field=doc.metadata.blog_id,
                            link_field=doc.prop.link,
                            content=content,
                        )
                    )

    return results


def _format_duplicate_error(by_id: dict[str, list[Path]]) -> str:
    lines: list[str] = []
    for bid, paths in by_id.items():
        lines.append(f"Duplicate blog_id: {bid!r}")
        for p in paths:
            lines.append(f"  {p.absolute().as_uri()}")
    return "\n".join(lines)


def _generate_unique_blog_id(taken: set[str]) -> str:
    for _ in range(_MAX_ID_GENERATION_RETRIES):
        bid = new_blog_id()
        if bid not in taken:
            return bid
    raise RuntimeError(
        f"failed to generate a unique blog_id within "
        f"{_MAX_ID_GENERATION_RETRIES} retries"
    )


def _make_valid_field(value):
    return DocField(status=FieldStatusEnum.VALID, raw=str(value), value=value)


def _make_valid_link_field(url: str) -> DocField[Link]:
    link = Link(title=url, url=url)
    return DocField(
        status=FieldStatusEnum.VALID,
        raw=f"[{url}]({url})",
        value=link,
    )


_LEVEL_PARSE_EMIT = {
    DocLevelEnum.subgroup: (parse_subgroup, emit_subgroup),
    DocLevelEnum.blog: (parse_blog, emit_blog),
}


def _write_back_doc(
    path: Path,
    content: str,
    level: DocLevelEnum,
    new_blog_id: str,
    new_link_url: str,
) -> None:
    """重新 parse + 替换 blog_id/link + emit 写回 (SubGroup 与 Blog 通用)."""
    parse_fn, emit_fn = _LEVEL_PARSE_EMIT[level]
    doc = parse_fn(content)
    new_metadata = doc.metadata.model_copy(
        update={"blog_id": _make_valid_field(new_blog_id)}
    )
    new_prop = doc.prop.model_copy(
        update={"link": _make_valid_link_field(new_link_url)}
    )
    new_doc = doc.model_copy(update={"metadata": new_metadata, "prop": new_prop})
    path.write_text(emit_fn(new_doc), encoding="utf-8")


# ============================================================================
# 公开 API
# ============================================================================


def repair_blog_ids(
    domain: str,
    prefix: str,
    dir_blogs: Path | None = None,
    with_index_html: bool = True,
    real_run: bool = False,
    verbose: bool = False,
) -> RepairReport:
    """
    扫 ``dir_blogs`` 下所有 SubGroup + Blog README.md, 修复 ``blog_id`` 与 ``link``.

    5 阶段: scan+parse -> 去重检查 -> 批量生成 -> 算 diff -> 回写.

    :param domain: 公开域名.
    :param prefix: URL 前缀.
    :param dir_blogs: 扫描根目录, 默认 :attr:`PathEnum.dir_blogs`.
    :param with_index_html: ``build_blog_url`` 的同名参数, 默认 True.
    :param real_run: 默认 False 即 dry-run. True 才真写文件.
    :param verbose: 默认 False 静默. True 时逐文件打印中间过程.

    :raises DuplicateBlogIdError: 存在重复 ``blog_id`` 时.
    :raises FileNotFoundError: ``dir_blogs`` 不存在.
    """
    with logger.disabled(disable=not verbose):
        return _repair_impl(
            domain=domain,
            prefix=prefix,
            dir_blogs=dir_blogs,
            with_index_html=with_index_html,
            real_run=real_run,
        )


def _repair_impl(
    domain: str,
    prefix: str,
    dir_blogs: Path | None,
    with_index_html: bool,
    real_run: bool,
) -> RepairReport:
    if dir_blogs is None:
        dir_blogs = path_enum.dir_blogs

    logger.ruler(f"🛠️  Repair blog_id + link (real_run={real_run})")
    logger.info("Legend:  ✅ no change  ✏️ will update  🆕 new blog_id  🔗 link fixed")
    logger.info(f"📂 scanning {dir_blogs}")

    if not dir_blogs.is_dir():
        raise FileNotFoundError(f"blogs directory not found: {dir_blogs}")

    # === 1. Scan + parse ===
    parsed = _scan_docs(dir_blogs)
    logger.info(f"🔍 found {len(parsed)} documents (subgroup + blog)")

    # === 2. Duplicate detection on VALID ids ===
    by_id: dict[str, list[Path]] = {}
    for pd in parsed:
        if pd.blog_id_field.is_valid:
            by_id.setdefault(pd.blog_id_field.value, []).append(pd.path)
    duplicates = {bid: paths for bid, paths in by_id.items() if len(paths) > 1}
    if duplicates:
        raise DuplicateBlogIdError(_format_duplicate_error(duplicates))

    # === 3. Batch generate new IDs ===
    taken: set[str] = set(by_id.keys())
    generated_for: dict[Path, str] = {}
    for pd in parsed:
        if not pd.blog_id_field.is_valid:
            new_id = _generate_unique_blog_id(taken)
            taken.add(new_id)
            generated_for[pd.path] = new_id

    # === 4. Compute diff ===
    to_update: list[DocUpdate] = []
    for pd in parsed:
        if pd.blog_id_field.is_valid:
            final_id = pd.blog_id_field.value
            blog_id_change: FieldChange | None = None
        else:
            final_id = generated_for[pd.path]
            blog_id_change = FieldChange(old=pd.blog_id_field.raw, new=final_id)

        target_link = build_blog_url(
            blog_id=final_id,
            domain=domain,
            prefix=prefix,
            with_index_html=with_index_html,
        )

        link_change: FieldChange | None = None
        current_link_url: str | None = None
        if pd.link_field.is_valid:
            current_link_url = pd.link_field.value.url
        if current_link_url != target_link:
            old_str = (
                current_link_url if current_link_url is not None else pd.link_field.raw
            )
            link_change = FieldChange(old=old_str, new=target_link)

        if blog_id_change or link_change:
            to_update.append(
                DocUpdate(
                    path=pd.path,
                    level=pd.level,
                    blog_id=blog_id_change,
                    link=link_change,
                )
            )
            tags = []
            if blog_id_change:
                tags.append(
                    f"🆕 blog_id={blog_id_change.old!r}->{blog_id_change.new!r}"
                )
            if link_change:
                tags.append("🔗 link")
            logger.info(f"  ✏️  {pd.path}  ({', '.join(tags)})")
        else:
            logger.info(f"  ✅ {pd.path}")

    # === 5. Write back (real run only) ===
    if real_run:
        path_to_parsed = {pd.path: pd for pd in parsed}
        for upd in to_update:
            pd = path_to_parsed[upd.path]
            final_id = upd.blog_id.new if upd.blog_id else pd.blog_id_field.value
            final_link = upd.link.new if upd.link else pd.link_field.value.url
            _write_back_doc(pd.path, pd.content, pd.level, final_id, final_link)
        logger.info(f"💾 wrote {len(to_update)} files")
    else:
        logger.info(f"📝 dry-run: would update {len(to_update)} files")

    return RepairReport(
        real_run=real_run,
        in_scope=len(parsed),
        to_update=to_update,
    )

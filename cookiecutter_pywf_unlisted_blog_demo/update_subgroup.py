# -*- coding: utf-8 -*-

"""
批量更新 SubGroup README.md 的 ``## 文章目录`` section.

利用 :mod:`.scanner` 扫描所有 Blog, 按 SubGroup 分组,
用 parser/emitter 重写每个 SubGroup 的 toc 字段.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from .emitter import emit_subgroup
from .logger import logger
from .models import DocField
from .models import FieldStatusEnum
from .models import Link
from .parser import parse_subgroup
from .scanner import list_blogs


@dataclasses.dataclass(frozen=True)
class SubGroupUpdateItem:
    """单个 SubGroup 的更新结果."""

    # fmt: off
    path: Path
    blog_count: int
    changed: bool
    # fmt: on


@dataclasses.dataclass(frozen=True)
class SubGroupUpdateReport:
    """``update_all_subgroups`` 的返回值."""

    # fmt: off
    real_run: bool
    items: list[SubGroupUpdateItem]
    # fmt: on

    #: ``subgroups`` 参数里没匹配上任何目录的名字 (通常是拼错了).
    #:
    #: **Why surface this:** 过滤器打错一个字的表现是 "0 个 SubGroup 被更新",
    #: 和 "全都已是最新" 长得一模一样. 不单独报出来, 用户会以为跑成功了.
    # fmt: off
    unmatched: list[str] = dataclasses.field(default_factory=list)
    # fmt: on

    @property
    def updated_count(self) -> int:
        return sum(1 for i in self.items if i.changed)

    @property
    def unchanged_count(self) -> int:
        return sum(1 for i in self.items if not i.changed)


def _build_toc_links(dir_blogs: Path, sg_path: Path, blog_docs: list) -> list[Link]:
    """从 Blog 列表构建 toc Link 列表.

    只包含 h1 和 link 都 VALID 的 Blog.

    **Why skip incomplete:** TOC 条目格式是 ``- [标题](URL)``, 缺 h1 就没标题,
    缺 link 就没 URL, 两者缺一都无法生成合法条目. 跳过而非报错是因为
    incomplete blog 应该由 ``repair`` 修复, TOC 更新只负责用已有的合法数据
    生成索引, 不承担数据修复职责.
    """
    links: list[Link] = []
    for blog in blog_docs:
        if blog.doc.prop.h1.is_valid and blog.doc.prop.link.is_valid:
            links.append(
                Link(
                    title=blog.doc.prop.h1.value,
                    url=blog.doc.prop.link.value.url,
                )
            )
        else:
            title = blog.doc.prop.h1.value or blog.blog_folder_name
            logger.info(f"    SKIP (incomplete): {title}")
    return links


def _find_unmatched_subgroups(
    requested: list[str] | None,
    result,
) -> list[str]:
    """找出 ``requested`` 里没匹配到任何目录的 SubGroup 全名.

    :param requested: ``<group>/<subgroup>`` 全名列表; None 表示没用过滤器.
    :param result: :func:`.scanner.list_blogs` 的返回值 (已经过滤过).
    """
    if not requested:
        return []
    found = {
        sg_entry.subgroup.full_folder_name
        for group in result.groups
        for sg_entry in group.subgroups
    }
    return [name for name in requested if name not in found]


def update_all_subgroups(
    dir_blogs: Path | None = None,
    subgroups: list[str] | None = None,
    real_run: bool = False,
    verbose: bool = False,
) -> SubGroupUpdateReport:
    """
    扫描所有 SubGroup 并更新其 ``README.md`` 的 ``## 文章目录`` section.

    利用 :func:`.scanner.list_blogs` 收集每个 SubGroup 下的 Blog,
    用 parser/emitter 重写 toc 字段.

    :param dir_blogs: 博客源目录, 默认 ``PathEnum.dir_blogs``.
    :param subgroups: 只更新这些 SubGroup, 用 ``<group>/<subgroup>`` 全名指定.
        None (默认) 表示全部. 例: ``["by-topic/sample-roadmap"]``.
    :param real_run: 默认 False 即 dry-run, 不写文件. True 才写回.
    :param verbose: True 时逐文件打印中间过程到 stderr.
    :returns: 更新报告.
    """
    with logger.disabled(disable=not verbose):
        logger.ruler("📝 Update SubGroup TOC")
        logger.info("Legend:  ✅ no change  ✏️ will update")

        result = list_blogs(
            dir_blogs=dir_blogs,
            valid_only=False,
            subgroups=subgroups,
        )
        unmatched = _find_unmatched_subgroups(requested=subgroups, result=result)
        for name in unmatched:
            logger.info(f"  ⚠️  no such subgroup: {name}")
        items: list[SubGroupUpdateItem] = []

        for group in result.groups:
            for sg_entry in group.subgroups:
                sg_path = Path(sg_entry.subgroup.path)
                readme_path = sg_path / "README.md"

                if not readme_path.is_file():
                    logger.info(f"  SKIP (no README.md): {sg_path}")
                    continue

                logger.info(f"  Processing: {readme_path}")

                # 构建新的 toc
                new_toc = _build_toc_links(
                    dir_blogs=dir_blogs,
                    sg_path=sg_path,
                    blog_docs=sg_entry.blogs,
                )

                # parse 当前内容
                original_text = readme_path.read_text(encoding="utf-8")
                doc = parse_subgroup(original_text)

                # 用 model_copy 替换 toc
                new_toc_field = DocField(
                    status=FieldStatusEnum.VALID,
                    raw="",
                    value=new_toc,
                )
                new_prop = doc.prop.model_copy(update={"toc": new_toc_field})
                new_doc = doc.model_copy(update={"prop": new_prop})
                new_text = emit_subgroup(new_doc)

                changed = new_text != original_text

                if changed:
                    logger.info(
                        f"    ✏️  CHANGED ({len(new_toc)} blogs)"
                        + (" -> will write" if real_run else " -> dry-run")
                    )
                    if real_run:
                        readme_path.write_text(new_text, encoding="utf-8")
                else:
                    logger.info(f"    ✅ UNCHANGED ({len(new_toc)} blogs)")

                items.append(
                    SubGroupUpdateItem(
                        path=readme_path,
                        blog_count=len(new_toc),
                        changed=changed,
                    )
                )

        return SubGroupUpdateReport(
            real_run=real_run,
            items=items,
            unmatched=unmatched,
        )

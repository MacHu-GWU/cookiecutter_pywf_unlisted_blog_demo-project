# -*- coding: utf-8 -*-

"""
Scanner v2 — 扫描 ``blogs/`` 目录, 列出 Group / SubGroup / Blog.

底层 API: :func:`list_groups`, :func:`list_subgroups`, :func:`list_blogs`.
"""

from __future__ import annotations

import re
from pathlib import Path
from functools import cached_property

from pydantic import BaseModel

from .models import BlogDoc
from .models import DocField
from .models import GroupDoc
from .models import SubGroupDoc
from .parser import parse_blog
from .parser import parse_group
from .parser import parse_subgroup
from .paths import path_enum

# 合法文件夹名: A-Z a-z 0-9 dash, 不允许其他特殊符号.
_VALID_FOLDER_NAME_RE = re.compile(r"^[A-Za-z0-9-]+$")

# Blog 文件夹名: 必须以数字开头, 其余同上.
_VALID_BLOG_FOLDER_NAME_RE = re.compile(r"^[0-9][A-Za-z0-9-]*$")


# ============================================================================
# 内部工具
# ============================================================================
def is_valid_group_folder_name(name: str) -> bool:
    """非隐藏目录且文件夹名合规 (``[A-Za-z0-9-]+``)."""
    return (name.startswith(".") is False) and (
        _VALID_FOLDER_NAME_RE.match(name) is not None
    )


def is_valid_group_dir(p: Path) -> bool:
    """非隐藏目录且文件夹名合规 (``[A-Za-z0-9-]+``)."""
    return p.is_dir() and is_valid_group_folder_name(p.name)


def is_valid_blog_folder_name(name: str) -> bool:
    """Blog 文件夹名合规: 数字开头, 其余 ``[A-Za-z0-9-]``."""
    return _VALID_BLOG_FOLDER_NAME_RE.match(name) is not None


def is_valid_blog_dir(p: Path) -> bool:
    """Blog 目录: 是目录且文件夹名以数字开头."""
    return p.is_dir() and is_valid_blog_folder_name(p.name)


def is_valid_h1(h1: str) -> bool:
    """
    校验 H1 标题是否合规.

    当前版本永远返回 True (宽松模式).

    **Why:** H1 内容是中英文混合的自由文本, 目前尚未确定需要禁止哪些字符
    或格式. 保留此函数是为了给 ``list_subgroups`` / ``list_blogs`` 的
    ``valid_only`` 过滤提供挂钩点. 一旦未来收紧规则 (例如限制长度或禁止
    特殊符号), 只需修改此函数, 上游调用方无需变动.
    """
    return True


def all_doc_field_valid(doc: BaseModel) -> bool:
    """递归检查 doc 中所有 DocField 是否均为 VALID."""
    for field_name in type(doc).model_fields:
        value = getattr(doc, field_name)
        if isinstance(value, DocField):
            if not value.is_valid:
                return False
        elif isinstance(value, BaseModel):
            if not all_doc_field_valid(value):
                return False
    return True


def collect_doc_problems(doc: BaseModel) -> list[str]:
    """从 Doc 模型中收集所有非 VALID 字段, 返回人类可读的问题列表.

    是 :func:`all_doc_field_valid` 的详细版: 后者只返回 bool,
    本函数列出每个有问题字段的路径和原因.
    """
    problems: list[str] = []
    _collect_problems_recursive(doc, "", problems)
    return problems


def _collect_problems_recursive(
    obj: BaseModel,
    prefix: str,
    problems: list[str],
) -> None:
    for field_name in type(obj).model_fields:
        value = getattr(obj, field_name)
        full_name = f"{prefix}{field_name}" if not prefix else f"{prefix}.{field_name}"
        if isinstance(value, DocField):
            if value.is_missing:
                problems.append(f"{full_name}: MISSING")
            elif value.is_invalid:
                err = value.error or "unknown error"
                problems.append(f"{full_name}: INVALID — {err}")
        elif isinstance(value, BaseModel):
            _collect_problems_recursive(value, full_name, problems)


# ============================================================================
# 数据模型 — list_groups
# ============================================================================


class Group(BaseModel):
    """单个 Group 的扫描结果."""

    # fmt: off
    path: str
    doc: GroupDoc
    # fmt: on

    @cached_property
    def group_folder_name(self) -> str:
        return Path(self.path).name


class ListGroupResult(BaseModel):
    """list_groups 的返回值."""

    # fmt: off
    groups: list[Group]
    # fmt: on

    def print(self):
        for group in self.groups:
            print(f"{group.group_folder_name} | {group.doc.prop.h1}")


# ============================================================================
# 数据模型 — list_subgroups
# ============================================================================


class SubGroup(BaseModel):
    """单个 SubGroup 的扫描结果."""

    # fmt: off
    path: str
    doc: SubGroupDoc
    # fmt: on

    @cached_property
    def subgroup_folder_name(self) -> str:
        return Path(self.path).name

    @cached_property
    def group_folder_name(self) -> str:
        return Path(self.path).parent.name

    @cached_property
    def full_folder_name(self) -> str:
        p = Path(self.path)
        p1 = p.parent.parent
        relpath = p.relative_to(p1)
        return "/".join(relpath.parts)


class ListSubGroupResultGroup(BaseModel):
    """list_subgroups 结果中的一个 Group 及其下属 SubGroup."""

    # fmt: off
    group: Group
    subgroups: list[SubGroup]
    # fmt: on


class ListSubGroupResult(BaseModel):
    """list_subgroups 的返回值."""

    # fmt: off
    groups: list[ListSubGroupResultGroup]
    # fmt: on

    def flatten(self) -> list[tuple[Group, SubGroup]]:
        """展平为 ``(group, subgroup)`` 列表, 避免双层循环."""
        pairs: list[tuple[Group, SubGroup]] = []
        for g in self.groups:
            for sg in g.subgroups:
                pairs.append((g.group, sg))
        return pairs

    def print(self):
        for group in self.groups:
            print(f"{group.group.group_folder_name} | {group.group.doc.prop.h1.value}")
            for subgroup in group.subgroups:
                print(f"{subgroup.full_folder_name} | {subgroup.doc.prop.h1.value}")


# ============================================================================
# 数据模型 — list_blogs
# ============================================================================


class Blog(BaseModel):
    """单个 Blog 的扫描结果."""

    # fmt: off
    path: str
    doc: BlogDoc
    # fmt: on

    @cached_property
    def blog_folder_name(self) -> str:
        return Path(self.path).name

    @cached_property
    def subgroup_folder_name(self) -> str:
        return Path(self.path).parent.name

    @cached_property
    def group_folder_name(self) -> str:
        return Path(self.path).parent.parent.name

    @cached_property
    def full_folder_name(self) -> str:
        p = Path(self.path)
        p1 = p.parent.parent.parent
        relpath = p.relative_to(p1)
        return "/".join(relpath.parts)


class ListBlogResultSubGroup(BaseModel):
    """list_blogs 结果中的一个 SubGroup 及其下属 Blog."""

    # fmt: off
    subgroup: SubGroup
    blogs: list[Blog]
    # fmt: on


class ListBlogResultGroup(BaseModel):
    """list_blogs 结果中的一个 Group 及其下属 SubGroup."""

    # fmt: off
    group: Group
    subgroups: list[ListBlogResultSubGroup]
    # fmt: on


class ListBlogResult(BaseModel):
    """list_blogs 的返回值."""

    # fmt: off
    groups: list[ListBlogResultGroup]
    # fmt: on

    def flatten(self) -> list[tuple[Group, SubGroup, Blog]]:
        """展平为 ``(group, subgroup, blog)`` 列表, 避免三层循环."""
        triples: list[tuple[Group, SubGroup, Blog]] = []
        for g in self.groups:
            for sg in g.subgroups:
                for b in sg.blogs:
                    triples.append((g.group, sg.subgroup, b))
        return triples

    def print(self):
        for group in self.groups:
            print(f"{group.group.group_folder_name} | {group.group.doc.prop.h1.value}")
            for sg in group.subgroups:
                print(
                    f"  {sg.subgroup.full_folder_name} | {sg.subgroup.doc.prop.h1.value}"
                )
                for blog in sg.blogs:
                    print(f"    {blog.full_folder_name} | {blog.doc.prop.h1.value}")


# ============================================================================
# 公开 API
# ============================================================================


def list_groups(
    dir_blogs: Path | None = None,
    valid_only: bool = True,
) -> ListGroupResult:
    """
    列出 ``blogs/`` 下的所有 Group.

    :param dir_blogs: 博客源目录, 默认 ``PathEnum.dir_blogs``.
    :param valid_only: 为 True 时只返回 README.md 全部字段 VALID 的 Group;
        为 False 时返回所有目录, README.md 不存在或 parse 失败则 doc 全部 MISSING.
    """
    dir_blogs = (dir_blogs or path_enum.dir_blogs).resolve()
    if not dir_blogs.is_dir():
        return ListGroupResult(groups=[])

    groups: list[Group] = []
    for p in sorted(dir_blogs.iterdir()):
        if not is_valid_group_dir(p):
            continue
        readme = p / "README.md"
        try:
            content = readme.read_text(encoding="utf-8")
            doc = parse_group(content)
        except (FileNotFoundError, OSError):
            doc = GroupDoc()

        if valid_only and not all_doc_field_valid(doc):
            continue

        groups.append(Group(path=str(p), doc=doc))

    return ListGroupResult(groups=groups)


def list_subgroups(
    dir_blogs: Path | None = None,
    valid_only: bool = True,
    groups: list[str] | None = None,
) -> ListSubGroupResult:
    """
    列出 ``blogs/`` 下所有 SubGroup, 按 Group 分组.

    :param dir_blogs: 博客源目录, 默认 ``PathEnum.dir_blogs``.
    :param valid_only: 为 True 时只返回 README.md 全部字段 VALID 的 SubGroup;
        为 False 时返回所有目录, README.md 不存在或 parse 失败则 doc 全部 MISSING.
    :param groups: 按 :class:`Group.group_folder_name` 文件夹名过滤; None 表示不过滤.
        例: ``["by-major", "by-role"]``.
    """
    dir_blogs = (dir_blogs or path_enum.dir_blogs).resolve()
    if not dir_blogs.is_dir():
        return ListSubGroupResult(groups=[])

    result_groups: list[ListSubGroupResultGroup] = []
    for group_dir in sorted(dir_blogs.iterdir()):
        if not is_valid_group_dir(group_dir):
            continue
        if groups is not None and group_dir.name not in groups:
            continue

        # parse group README
        group_readme = group_dir / "README.md"
        try:
            content = group_readme.read_text(encoding="utf-8")
            group_doc = parse_group(content)
        except (FileNotFoundError, OSError):
            group_doc = GroupDoc()

        group = Group(path=str(group_dir), doc=group_doc)

        # scan subgroups
        sub_groups: list[SubGroup] = []
        for sg_dir in sorted(group_dir.iterdir()):
            if not is_valid_group_dir(sg_dir):
                continue
            sg_readme = sg_dir / "README.md"
            try:
                content = sg_readme.read_text(encoding="utf-8")
                sg_doc = parse_subgroup(content)
            except (FileNotFoundError, OSError):
                sg_doc = SubGroupDoc()

            if valid_only and not all_doc_field_valid(sg_doc):
                continue

            sub_groups.append(SubGroup(path=str(sg_dir), doc=sg_doc))

        result_groups.append(ListSubGroupResultGroup(group=group, subgroups=sub_groups))

    return ListSubGroupResult(groups=result_groups)


def list_blogs(
    dir_blogs: Path | None = None,
    valid_only: bool = True,
    subgroups: list[str] | None = None,
) -> ListBlogResult:
    """
    列出 ``blogs/`` 下所有 Blog, 按 Group / SubGroup 分组.

    :param dir_blogs: 博客源目录, 默认 ``PathEnum.dir_blogs``.
    :param valid_only: 为 True 时只返回 README.md 全部字段 VALID 的 Blog;
        为 False 时返回所有目录, README.md 不存在或 parse 失败则 doc 全部 MISSING.
        只过滤 Blog 层级, Group 和 SubGroup 作为容器始终出现.
    :param subgroups: 按 :class:`SubGroup.full_folder_name` 过滤; None 表示不过滤.
        例: ``["by-major/applied-mathematics", "by-role/ai-engineer"]``.
    """
    dir_blogs = (dir_blogs or path_enum.dir_blogs).resolve()
    if not dir_blogs.is_dir():
        return ListBlogResult(groups=[])

    # 预处理 subgroups filter: 按 group_name 分桶
    sg_filter: dict[str, set[str]] | None = None
    if subgroups is not None:
        sg_filter = {}
        for full_name in subgroups:
            parts = full_name.split("/", 1)
            if len(parts) == 2:
                sg_filter.setdefault(parts[0], set()).add(parts[1])

    result_groups: list[ListBlogResultGroup] = []
    for group_dir in sorted(dir_blogs.iterdir()):
        if not is_valid_group_dir(group_dir):
            continue
        if sg_filter is not None and group_dir.name not in sg_filter:
            continue

        # parse group README
        group_readme = group_dir / "README.md"
        try:
            content = group_readme.read_text(encoding="utf-8")
            group_doc = parse_group(content)
        except (FileNotFoundError, OSError):
            group_doc = GroupDoc()

        group = Group(path=str(group_dir), doc=group_doc)

        # scan subgroups
        result_subgroups: list[ListBlogResultSubGroup] = []
        for sg_dir in sorted(group_dir.iterdir()):
            if not is_valid_group_dir(sg_dir):
                continue
            if sg_filter is not None and sg_dir.name not in sg_filter.get(
                group_dir.name, set()
            ):
                continue

            # parse subgroup README
            sg_readme = sg_dir / "README.md"
            try:
                content = sg_readme.read_text(encoding="utf-8")
                sg_doc = parse_subgroup(content)
            except (FileNotFoundError, OSError):
                sg_doc = SubGroupDoc()

            subgroup = SubGroup(path=str(sg_dir), doc=sg_doc)

            # scan blogs
            blogs: list[Blog] = []
            for blog_dir in sorted(sg_dir.iterdir()):
                if not is_valid_blog_dir(blog_dir):
                    continue
                blog_readme = blog_dir / "README.md"
                try:
                    content = blog_readme.read_text(encoding="utf-8")
                    blog_doc = parse_blog(content)
                except (FileNotFoundError, OSError):
                    blog_doc = BlogDoc()

                if valid_only and not all_doc_field_valid(blog_doc):
                    continue

                blogs.append(Blog(path=str(blog_dir), doc=blog_doc))

            result_subgroups.append(
                ListBlogResultSubGroup(subgroup=subgroup, blogs=blogs)
            )

        result_groups.append(
            ListBlogResultGroup(group=group, subgroups=result_subgroups)
        )

    return ListBlogResult(groups=result_groups)

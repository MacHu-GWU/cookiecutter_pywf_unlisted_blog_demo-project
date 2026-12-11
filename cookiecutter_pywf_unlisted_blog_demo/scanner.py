# -*- coding: utf-8 -*-

"""
Scanner v2: scan the ``blogs/`` directory and list Group / SubGroup / Blog.

Low-level API: :func:`list_groups`, :func:`list_subgroups`, :func:`list_blogs`.
"""

from __future__ import annotations

import re
from pathlib import Path
from functools import cached_property

from pydantic import BaseModel

from .constants import DERIVED_METADATA_KEYS
from .models import BlogDoc
from .models import DocField
from .models import GroupDoc
from .models import SubGroupDoc
from .parser import parse_blog
from .parser import parse_group
from .parser import parse_subgroup
from .paths import path_enum

# Valid folder name: A-Z a-z 0-9 and dash; no other special characters.
_VALID_FOLDER_NAME_RE = re.compile(r"^[A-Za-z0-9-]+$")

# Blog folder name: must start with a digit; otherwise same as above.
_VALID_BLOG_FOLDER_NAME_RE = re.compile(r"^[0-9][A-Za-z0-9-]*$")


# ============================================================================
# Internal helpers
# ============================================================================
def is_valid_group_folder_name(name: str) -> bool:
    """Not hidden, and the folder name matches ``[A-Za-z0-9-]+``."""
    return (name.startswith(".") is False) and (
        _VALID_FOLDER_NAME_RE.match(name) is not None
    )


def is_valid_group_dir(p: Path) -> bool:
    """A non-hidden directory whose name matches ``[A-Za-z0-9-]+``."""
    return p.is_dir() and is_valid_group_folder_name(p.name)


def is_valid_blog_folder_name(name: str) -> bool:
    """Valid blog folder name: starts with a digit, the rest is ``[A-Za-z0-9-]``."""
    return _VALID_BLOG_FOLDER_NAME_RE.match(name) is not None


def is_valid_blog_dir(p: Path) -> bool:
    """Blog directory: a directory whose name starts with a digit."""
    return p.is_dir() and is_valid_blog_folder_name(p.name)


def is_valid_h1(h1: str) -> bool:
    """
    Check whether an H1 title is valid.

    Currently always returns True (lenient mode).

    **Why:** the H1 is free text mixing Chinese and English, and it is not yet
    decided which characters or formats to forbid. The function exists as a
    hook for the ``valid_only`` filter of ``list_subgroups`` / ``list_blogs``.
    If the rules are tightened later (for example a length limit or banned
    symbols), only this function changes; callers stay the same.
    """
    return True


def all_doc_field_valid(doc: BaseModel) -> bool:
    """Recursively check that every DocField in ``doc`` is VALID."""
    for field_name in type(doc).model_fields:
        value = getattr(doc, field_name)
        if isinstance(value, DocField):
            if value.is_missing and field_name in DERIVED_METADATA_KEYS:
                continue
            if not value.is_valid:
                return False
        elif isinstance(value, BaseModel):
            if not all_doc_field_valid(value):
                return False
    return True


def collect_doc_problems(doc: BaseModel) -> list[str]:
    """Collect every non-VALID field of a Doc model as human-readable problems.

    The detailed version of :func:`all_doc_field_valid`: that one returns only
    a bool, this one lists the path and reason of each bad field.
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
            if value.is_missing and field_name in DERIVED_METADATA_KEYS:
                continue
            if value.is_missing:
                problems.append(f"{full_name}: MISSING")
            elif value.is_invalid:
                err = value.error or "unknown error"
                problems.append(f"{full_name}: INVALID — {err}")
        elif isinstance(value, BaseModel):
            _collect_problems_recursive(value, full_name, problems)


# ============================================================================
# Data models: list_groups
# ============================================================================


class Group(BaseModel):
    """Scan result of one Group."""

    # fmt: off
    path: str
    doc: GroupDoc
    # fmt: on

    @cached_property
    def group_folder_name(self) -> str:
        return Path(self.path).name


class ListGroupResult(BaseModel):
    """Return value of list_groups."""

    # fmt: off
    groups: list[Group]
    # fmt: on

    def print(self):
        for group in self.groups:
            print(f"{group.group_folder_name} | {group.doc.prop.h1}")


# ============================================================================
# Data models: list_subgroups
# ============================================================================


class SubGroup(BaseModel):
    """Scan result of one SubGroup."""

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
    """One Group and its SubGroups in a list_subgroups result."""

    # fmt: off
    group: Group
    subgroups: list[SubGroup]
    # fmt: on


class ListSubGroupResult(BaseModel):
    """Return value of list_subgroups."""

    # fmt: off
    groups: list[ListSubGroupResultGroup]
    # fmt: on

    def flatten(self) -> list[tuple[Group, SubGroup]]:
        """Flatten into a list of ``(group, subgroup)`` to avoid a nested loop."""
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
# Data models: list_blogs
# ============================================================================


class Blog(BaseModel):
    """Scan result of one Blog."""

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
    """One SubGroup and its Blogs in a list_blogs result."""

    # fmt: off
    subgroup: SubGroup
    blogs: list[Blog]
    # fmt: on


class ListBlogResultGroup(BaseModel):
    """One Group and its SubGroups in a list_blogs result."""

    # fmt: off
    group: Group
    subgroups: list[ListBlogResultSubGroup]
    # fmt: on


class ListBlogResult(BaseModel):
    """Return value of list_blogs."""

    # fmt: off
    groups: list[ListBlogResultGroup]
    # fmt: on

    def flatten(self) -> list[tuple[Group, SubGroup, Blog]]:
        """Flatten into a list of ``(group, subgroup, blog)`` to avoid a triple loop."""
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
# Public API
# ============================================================================


def list_groups(
    dir_blogs: Path | None = None,
    valid_only: bool = True,
) -> ListGroupResult:
    """
    List all Groups under ``blogs/``.

    :param dir_blogs: blog source directory, defaults to ``PathEnum.dir_blogs``.
    :param valid_only: if True, return only Groups whose README.md fields are
        all VALID; if False, return every directory, and a missing or
        unparsable README.md gives a doc with all fields MISSING.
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
    List all SubGroups under ``blogs/``, grouped by Group.

    :param dir_blogs: blog source directory, defaults to ``PathEnum.dir_blogs``.
    :param valid_only: if True, return only SubGroups whose README.md fields
        are all VALID; if False, return every directory, and a missing or
        unparsable README.md gives a doc with all fields MISSING.
    :param groups: filter by folder name (:class:`Group.group_folder_name`);
        None means no filter. Example: ``["by-major", "by-role"]``.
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
    List all Blogs under ``blogs/``, grouped by Group / SubGroup.

    :param dir_blogs: blog source directory, defaults to ``PathEnum.dir_blogs``.
    :param valid_only: if True, return only Blogs whose README.md fields are
        all VALID; if False, return every directory, and a missing or
        unparsable README.md gives a doc with all fields MISSING.
        Only the Blog level is filtered; Groups and SubGroups always appear
        as containers.
    :param subgroups: filter by :class:`SubGroup.full_folder_name`; None means
        no filter. Example: ``["by-major/applied-mathematics", "by-role/ai-engineer"]``.
    """
    dir_blogs = (dir_blogs or path_enum.dir_blogs).resolve()
    if not dir_blogs.is_dir():
        return ListBlogResult(groups=[])

    # Preprocess the subgroups filter: bucket by group_name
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

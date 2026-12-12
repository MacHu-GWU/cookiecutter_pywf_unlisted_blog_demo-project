# -*- coding: utf-8 -*-

"""
Scan ``blogs/`` and list Group / SubGroup / Blog with their parsed READMEs.

Layer: L3 local read. I/O: reads blogs/.

Scanner v2: scan the ``blogs/`` directory and list Group / SubGroup / Blog.

Low-level API: :func:`list_groups`, :func:`list_subgroups`, :func:`list_blogs`.
"""

from __future__ import annotations

import typing as T

from functools import cached_property
from pathlib import Path

from pydantic import BaseModel

from .constants import README_FILENAME
from .paths import path_enum
from .m11_models import all_doc_field_valid
from .m11_models import BlogDoc
from .m11_models import GroupDoc
from .m11_models import PageKindEnum
from .m11_models import SubGroupDoc
from .m14_files import is_valid_blog_folder_name
from .m14_files import is_valid_group_folder_name
from .m23_parser import parse_blog
from .m23_parser import parse_group
from .m23_parser import parse_subgroup


def is_valid_group_dir(p: Path) -> bool:
    """A non-hidden directory whose name matches ``[A-Za-z0-9-]+``."""
    return p.is_dir() and is_valid_group_folder_name(p.name)


def is_valid_blog_dir(p: Path) -> bool:
    """Blog directory: a directory whose name starts with a digit."""
    return p.is_dir() and is_valid_blog_folder_name(p.name)


def _read_doc(readme: Path, parse: T.Callable, empty: T.Callable):
    """Parse a README; a missing or unreadable file gives an empty doc (all fields MISSING)."""
    try:
        return parse(readme.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError):
        return empty()


def iter_page_readmes(dir_blogs: Path) -> T.Iterator[tuple[PageKindEnum, Path]]:
    """
    Every subgroup and blog README that exists under ``dir_blogs``, as
    ``(kind, path)``: each subgroup README, then its blogs', in folder name
    order. Paths are built on ``dir_blogs`` as given (not resolved).
    """
    for group_dir in sorted(dir_blogs.iterdir()):
        if not is_valid_group_dir(group_dir):
            continue
        for sg_dir in sorted(group_dir.iterdir()):
            if not is_valid_group_dir(sg_dir):
                continue
            sg_readme = sg_dir / README_FILENAME
            if sg_readme.is_file():
                yield PageKindEnum.subgroup, sg_readme
            for blog_dir in sorted(sg_dir.iterdir()):
                if not is_valid_blog_dir(blog_dir):
                    continue
                blog_readme = blog_dir / README_FILENAME
                if blog_readme.is_file():
                    yield PageKindEnum.blog, blog_readme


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
            print(f"{group.group_folder_name} | {group.doc.prop.h1.value}")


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
        doc = _read_doc(p / README_FILENAME, parse_group, GroupDoc)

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
        group_doc = _read_doc(group_dir / README_FILENAME, parse_group, GroupDoc)

        group = Group(path=str(group_dir), doc=group_doc)

        # scan subgroups
        sub_groups: list[SubGroup] = []
        for sg_dir in sorted(group_dir.iterdir()):
            if not is_valid_group_dir(sg_dir):
                continue
            sg_doc = _read_doc(sg_dir / README_FILENAME, parse_subgroup, SubGroupDoc)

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
        group_doc = _read_doc(group_dir / README_FILENAME, parse_group, GroupDoc)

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
            sg_doc = _read_doc(sg_dir / README_FILENAME, parse_subgroup, SubGroupDoc)

            subgroup = SubGroup(path=str(sg_dir), doc=sg_doc)

            # scan blogs
            blogs: list[Blog] = []
            for blog_dir in sorted(sg_dir.iterdir()):
                if not is_valid_blog_dir(blog_dir):
                    continue
                blog_doc = _read_doc(blog_dir / README_FILENAME, parse_blog, BlogDoc)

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

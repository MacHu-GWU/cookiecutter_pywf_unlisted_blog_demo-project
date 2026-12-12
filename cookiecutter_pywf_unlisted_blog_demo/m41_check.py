# -*- coding: utf-8 -*-

"""
The rules ``ulblog check`` applies on top of per-field parsing.

Layer: L4 checks. I/O: none (pure).

Per-field problems come from the tri-state parse
(:func:`~.m11_models.collect_doc_problems`); this module adds the cross-field
date rules (:func:`collect_date_problems`) and runs both over a scan result,
one function per level, for ``ulblog check``. The CLI only prints what these
return. The git-based warning lives in :mod:`.m42_git_freshness`.
"""

from __future__ import annotations

import dataclasses

from datetime import date

from .m11_models import all_doc_field_valid
from .m11_models import BaseMetadata
from .m11_models import collect_doc_problems
from .m31_scanner import ListBlogResult
from .m31_scanner import ListGroupResult
from .m31_scanner import ListSubGroupResult


def collect_date_problems(
    metadata: BaseMetadata, today: date | None = None
) -> list[str]:
    """
    Cross-field date problems of one README, in the style of
    :func:`~.m11_models.collect_doc_problems`. Only VALID dates are compared.

    :param today: defaults to :meth:`date.today`.
    """
    today = today or date.today()
    problems: list[str] = []
    created, updated = metadata.created_at, metadata.updated_at
    for name, field in (("created_at", created), ("updated_at", updated)):
        if field.is_valid and field.value > today:
            problems.append(f"{name}: INVALID — {field.value} is in the future")
    if created.is_valid and updated.is_valid and updated.value < created.value:
        problems.append(
            f"updated_at: INVALID — {updated.value} is earlier than "
            f"created_at {created.value}"
        )
    return problems


@dataclasses.dataclass(frozen=True)
class DocCheck:
    """One README that failed ``check``: its number in the listing, path, problems."""

    # fmt: off
    index: int  #: 1-based position among all READMEs of its level.
    path: str  #: The folder of the README.
    problems: list[str]  #: Human-readable problems, one per bad field or rule.
    # fmt: on


def check_groups(result: ListGroupResult) -> list[DocCheck]:
    """Groups whose README has a non-VALID field."""
    failed: list[DocCheck] = []
    for i, group in enumerate(result.groups, 1):
        if all_doc_field_valid(group.doc):
            continue
        failed.append(DocCheck(i, group.path, collect_doc_problems(group.doc)))
    return failed


def check_subgroups(
    result: ListSubGroupResult, today: date | None = None
) -> list[DocCheck]:
    """Subgroups with a non-VALID field or a date problem."""
    failed: list[DocCheck] = []
    for i, (_, subgroup) in enumerate(result.flatten(), 1):
        problems = collect_doc_problems(subgroup.doc)
        problems += collect_date_problems(subgroup.doc.metadata, today)
        if problems:
            failed.append(DocCheck(i, subgroup.path, problems))
    return failed


def check_blogs(result: ListBlogResult, today: date | None = None) -> list[DocCheck]:
    """Blogs with a non-VALID field or a date problem."""
    failed: list[DocCheck] = []
    for i, (_, _, blog) in enumerate(result.flatten(), 1):
        problems = collect_doc_problems(blog.doc)
        problems += collect_date_problems(blog.doc.metadata, today)
        if problems:
            failed.append(DocCheck(i, blog.path, problems))
    return failed

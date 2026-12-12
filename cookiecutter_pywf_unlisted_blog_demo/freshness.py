# -*- coding: utf-8 -*-

"""
Date checks for ``check``: the rules a single field cannot see on its own.

- :func:`collect_date_problems` (an error): ``updated_at`` earlier than
  ``created_at``, or either date in the future.
- :func:`find_stale_updated_at` (a warning): a blog README whose body changed
  against git ``HEAD`` while its ``updated_at`` stayed the same. ``updated_at``
  is maintained by hand, and this is the moment it is usually forgotten.

The git check runs one ``git diff --name-only`` for the whole tree, then one
``git show`` per changed README, so it stays fast however many posts there
are. Outside a git work tree, or without git, it reports nothing.
"""

from __future__ import annotations

import subprocess
from datetime import date
from pathlib import Path

from .local_link import strip_local_link
from .models import BaseMetadata
from .parser import parse_blog

_README = "README.md"


def collect_date_problems(
    metadata: BaseMetadata, today: date | None = None
) -> list[str]:
    """
    Cross-field date problems of one README, in the style of
    :func:`~.scanner.collect_doc_problems`. Only VALID dates are compared.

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


def _git(args: list[str], cwd: Path) -> str | None:
    """stdout of a git command, or ``None`` if git fails or is missing."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def _body_and_updated_at(text: str) -> tuple[str, object]:
    doc = parse_blog(text)
    body = strip_local_link(doc.prop.body.raw or "").strip()
    return body, doc.metadata.updated_at.value


def find_stale_updated_at(dir_blogs: Path) -> list[Path]:
    """
    Blog READMEs under ``dir_blogs`` whose body differs from git ``HEAD``
    while ``updated_at`` does not. New (untracked) files are not reported.
    Subgroup READMEs are not checked: their 文章目录 is rewritten by tools.
    """
    top = _git(["rev-parse", "--show-toplevel"], cwd=dir_blogs)
    if top is None:
        return []
    root = Path(top.strip())
    changed = _git(["diff", "--name-only", "HEAD", "--", "."], cwd=dir_blogs)
    if not changed:
        return []
    stale: list[Path] = []
    for rel in changed.splitlines():
        path = root / rel
        # Blog READMEs only: blogs/<group>/<subgroup>/<blog>/README.md
        if path.name != _README or not path.is_file():
            continue
        if len(path.relative_to(dir_blogs.resolve()).parts) != 4:
            continue
        old_text = _git(["show", f"HEAD:{rel}"], cwd=root)
        if old_text is None:
            continue
        old_body, old_updated = _body_and_updated_at(old_text)
        new_body, new_updated = _body_and_updated_at(path.read_text(encoding="utf-8"))
        if old_body != new_body and old_updated == new_updated:
            stale.append(path)
    return stale

# -*- coding: utf-8 -*-

"""
Batch-update the ``## 文章目录`` section of SubGroup README.md files.

Scans every Blog with :mod:`.scanner`, groups them by SubGroup, and rewrites
each SubGroup's toc field through the parser/emitter.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from .emitter import emit_subgroup
from .logger import logger
from .models import DocField
from .models import FieldStatusEnum
from .models import Link
from .parser import frontmatter_error
from .parser import parse_subgroup
from .scanner import list_blogs
from .utils import build_blog_url


@dataclasses.dataclass(frozen=True)
class SubGroupUpdateItem:
    """Update result of a single SubGroup."""

    # fmt: off
    path: Path
    blog_count: int
    changed: bool
    # fmt: on


@dataclasses.dataclass(frozen=True)
class SubGroupUpdateReport:
    """Return value of ``update_all_subgroups``."""

    # fmt: off
    real_run: bool
    items: list[SubGroupUpdateItem]
    # fmt: on

    #: Names in the ``subgroups`` argument that matched no directory (usually typos).
    #:
    #: **Why surface this:** a one-character typo in the filter shows up as
    #: "0 SubGroups updated", which looks exactly like "everything is up to date".
    #: Without reporting it separately, the user would think the run succeeded.
    # fmt: off
    unmatched: list[str] = dataclasses.field(default_factory=list)
    #: SubGroup READMEs skipped because their front matter is not valid YAML:
    #: rewriting them would drop what the author typed.
    unreadable: list[Path] = dataclasses.field(default_factory=list)
    # fmt: on

    @property
    def updated_count(self) -> int:
        return sum(1 for i in self.items if i.changed)

    @property
    def unchanged_count(self) -> int:
        return sum(1 for i in self.items if not i.changed)


def select_toc_blogs(blogs: list) -> list:
    """
    The blogs of one subgroup that get a TOC entry, in folder order: those
    whose ``blog_id`` and H1 are both VALID and that are not drafts.

    The builder uses the same selection for the subgroup's AI reader link, so
    the 文章目录 and the AI reader prompt always list the same posts.

    **Why skip incomplete:** a TOC entry has the form ``- [title](URL)``.
    Without an H1 there is no title, without a ``blog_id`` there is no URL.
    Incomplete blogs are for ``repair`` and ``check`` to fix; the TOC is built
    only from data that is already valid.

    :param blogs: :class:`.scanner.Blog` items of one subgroup.
    """
    return [
        blog
        for blog in blogs
        if blog.doc.metadata.blog_id.is_valid
        and blog.doc.prop.h1.is_valid
        and not blog.doc.metadata.is_draft
    ]


def build_toc_links(blog_docs: list, domain: str, prefix: str) -> list[Link]:
    """
    The 文章目录 entries of one subgroup, linking each post's page: the posts
    :func:`select_toc_blogs` picks. ``update-subgroup`` writes them into the
    README; the build renders the same list onto the published page.
    """
    selected = select_toc_blogs(blog_docs)
    for blog in blog_docs:
        if blog not in selected:
            title = blog.doc.prop.h1.value or blog.blog_folder_name
            reason = "draft" if blog.doc.metadata.is_draft else "incomplete"
            logger.info(f"    SKIP ({reason}): {title}")
    return [
        Link(
            title=blog.doc.prop.h1.value,
            url=build_blog_url(
                blog_id=blog.doc.metadata.blog_id.value, domain=domain, prefix=prefix
            ),
        )
        for blog in selected
    ]


def _find_unmatched_subgroups(
    requested: list[str] | None,
    result,
) -> list[str]:
    """Find the full SubGroup names in ``requested`` that matched no directory.

    :param requested: list of ``<group>/<subgroup>`` full names; None means no filter was used.
    :param result: return value of :func:`.scanner.list_blogs` (already filtered).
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
    domain: str,
    prefix: str,
    dir_blogs: Path | None = None,
    subgroups: list[str] | None = None,
    real_run: bool = False,
    verbose: bool = False,
) -> SubGroupUpdateReport:
    """
    Scan every SubGroup and update the ``## 文章目录`` section of its ``README.md``.

    Collects the Blogs under each SubGroup with :func:`.scanner.list_blogs` and
    rewrites the toc field through the parser/emitter.

    :param domain: public domain, for the TOC links.
    :param prefix: public URL prefix, for the TOC links.
    :param dir_blogs: blog source directory, defaults to ``PathEnum.dir_blogs``.
    :param subgroups: update only these SubGroups, given as ``<group>/<subgroup>``
        full names. None (the default) means all. Example:
        ``["by-topic/sample-roadmap"]``.
    :param real_run: default False means dry-run, no files written; only True
        writes back.
    :param verbose: if True, print progress per file to stderr.
    :returns: the update report.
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
        unreadable: list[Path] = []

        for group in result.groups:
            for sg_entry in group.subgroups:
                sg_path = Path(sg_entry.subgroup.path)
                readme_path = sg_path / "README.md"

                if not readme_path.is_file():
                    logger.info(f"  SKIP (no README.md): {sg_path}")
                    continue

                logger.info(f"  Processing: {readme_path}")

                # Build the new toc
                new_toc = build_toc_links(
                    blog_docs=sg_entry.blogs,
                    domain=domain,
                    prefix=prefix,
                )

                # Parse the current content
                original_text = readme_path.read_text(encoding="utf-8")
                error = frontmatter_error(original_text)
                if error is not None:
                    logger.info(f"    ⚠️  {error}; fix it by hand, skipped")
                    unreadable.append(readme_path)
                    continue
                doc = parse_subgroup(original_text)

                # Replace the toc via model_copy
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
            unreadable=unreadable,
        )

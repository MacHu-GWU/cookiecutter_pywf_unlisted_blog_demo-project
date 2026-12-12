# -*- coding: utf-8 -*-

"""
Which posts a subgroup's 文章目录 lists, and its links.

Layer: L5 page artifacts. I/O: none (pure).
"""

from __future__ import annotations

from .logger import logger
from .m11_models import Link
from .m13_urls import build_blog_md_url
from .m13_urls import build_blog_url
from .m31_scanner import Blog


def select_toc_blogs(blogs: list[Blog]) -> list[Blog]:
    """
    The blogs of one subgroup that get a TOC entry, in folder order: those
    whose ``blog_id`` and H1 are both VALID and that are not drafts.

    The builder uses the same selection for the subgroup's AI reader link, so
    the 文章目录 and the AI reader prompt always list the same posts.

    **Why skip incomplete:** a TOC entry has the form ``- [title](URL)``.
    Without an H1 there is no title, without a ``blog_id`` there is no URL.
    Incomplete blogs are for ``repair`` and ``check`` to fix; the TOC is built
    only from data that is already valid.

    :param blogs: :class:`.m31_scanner.Blog` items of one subgroup.
    """
    return [
        blog
        for blog in blogs
        if blog.doc.metadata.blog_id.is_valid
        and blog.doc.prop.h1.is_valid
        and not blog.doc.metadata.is_draft
    ]


def build_toc_links(blog_docs: list[Blog], domain: str, prefix: str) -> list[Link]:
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


def build_toc_articles(blogs: list[Blog], domain: str, prefix: str) -> list[Link]:
    """
    The posts a subgroup's AI reader prompt lists: the same selection as
    :func:`build_toc_links`, each linking the post's raw markdown
    (``index.md``) instead of its page.
    """
    return [
        Link(
            title=b.doc.prop.h1.value,
            url=build_blog_md_url(
                blog_id=b.doc.metadata.blog_id.value, domain=domain, prefix=prefix
            ),
        )
        for b in select_toc_blogs(blogs)
    ]

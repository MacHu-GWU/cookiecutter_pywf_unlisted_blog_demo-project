# -*- coding: utf-8 -*-

"""
Parse, change one field, emit: the text-level rewrites the write-back tools
share.

Layer: L2 document text. I/O: none (pure).

``update-subgroup`` and the build both replace a subgroup's 文章目录, and
``repair-blog-ids`` fills a ``blog_id``. Each goes through the parser and the
emitter, so the rest of the README comes back exactly as the emitter writes it
(see :mod:`.m24_emitter`).
"""

from __future__ import annotations

from .m11_models import Link
from .m11_models import PageKindEnum
from .m11_models import valid_field
from .m23_parser import parse_blog
from .m23_parser import parse_subgroup
from .m24_emitter import emit_blog
from .m24_emitter import emit_subgroup

_PARSE_EMIT = {
    PageKindEnum.subgroup: (parse_subgroup, emit_subgroup),
    PageKindEnum.blog: (parse_blog, emit_blog),
}


def replace_subgroup_toc(text: str, toc: list[Link]) -> str:
    """A subgroup README with its ``## 文章目录`` replaced by ``toc``."""
    doc = parse_subgroup(text)
    new_prop = doc.prop.model_copy(update={"toc": valid_field(toc, raw="")})
    return emit_subgroup(doc.model_copy(update={"prop": new_prop}))


def replace_blog_id(text: str, kind: PageKindEnum, blog_id: str) -> str:
    """A subgroup or blog README with its ``blog_id`` set to ``blog_id``."""
    parse_fn, emit_fn = _PARSE_EMIT[kind]
    doc = parse_fn(text)
    new_metadata = doc.metadata.model_copy(update={"blog_id": valid_field(blog_id)})
    return emit_fn(doc.model_copy(update={"metadata": new_metadata}))

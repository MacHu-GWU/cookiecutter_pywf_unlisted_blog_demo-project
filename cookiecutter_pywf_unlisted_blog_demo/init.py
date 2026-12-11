# -*- coding: utf-8 -*-

"""
初始化 Group / SubGroup / Blog 目录的 README.md.

三个公开函数参数均为必选值, 不涉及环境变量或路径解析;
CLI 层负责 env var 回退和路径归一化后再调用本模块.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .emitter import emit_blog
from .emitter import emit_group
from .emitter import emit_subgroup
from .models import BlogDoc
from .models import BlogMetadata
from .models import BlogProperty
from .models import DocField
from .models import FieldStatusEnum
from .models import GroupDoc
from .models import GroupProperty
from .models import Link
from .models import SubGroupDoc
from .models import SubGroupMetadata
from .models import SubGroupProperty
from .utils import build_blog_url
from .utils import new_blog_id


def _valid_field(value):
    """快捷构造一个 VALID DocField."""
    return DocField(status=FieldStatusEnum.VALID, raw=str(value), value=value)


def _valid_link_field(url: str) -> DocField[Link]:
    link = Link(title=url, url=url)
    return DocField(
        status=FieldStatusEnum.VALID,
        raw=f"[{url}]({url})",
        value=link,
    )


def init_group(dir_path: Path, h1: str) -> Path:
    """
    在 ``dir_path`` 下创建 Group README.md.

    :param dir_path: 目标目录 (会自动 mkdir).
    :param h1: H1 标题.
    :returns: 写入的 README.md 路径.
    :raises FileExistsError: README.md 已存在.
    """
    readme = dir_path / "README.md"
    if readme.exists():
        raise FileExistsError(f"README.md already exists: {readme}")
    doc = GroupDoc(
        prop=GroupProperty(h1=_valid_field(h1)),
    )
    content = emit_group(doc)
    dir_path.mkdir(parents=True, exist_ok=True)
    readme.write_text(content, encoding="utf-8")
    return readme


def init_subgroup(
    dir_path: Path,
    h1: str,
    domain: str,
    prefix: str,
) -> Path:
    """
    在 ``dir_path`` 下创建 SubGroup README.md.

    自动生成 ``blog_id``, 拼接 ``本文链接``, ``更新时间`` 设为当天.

    :param dir_path: 目标目录 (会自动 mkdir).
    :param h1: H1 标题.
    :param domain: R2 公开域名.
    :param prefix: R2 prefix.
    :returns: 写入的 README.md 路径.
    :raises FileExistsError: README.md 已存在.
    """
    readme = dir_path / "README.md"
    if readme.exists():
        raise FileExistsError(f"README.md already exists: {readme}")
    blog_id = new_blog_id()
    link_url = build_blog_url(blog_id=blog_id, domain=domain, prefix=prefix)
    doc = SubGroupDoc(
        metadata=SubGroupMetadata(blog_id=_valid_field(blog_id)),
        prop=SubGroupProperty(
            h1=_valid_field(h1),
            update_at=_valid_field(date.today()),
            link=_valid_link_field(link_url),
            toc=DocField(status=FieldStatusEnum.VALID, raw="", value=[]),
        ),
    )
    content = emit_subgroup(doc)
    dir_path.mkdir(parents=True, exist_ok=True)
    readme.write_text(content, encoding="utf-8")
    return readme


def init_blog(
    dir_path: Path,
    h1: str,
    domain: str,
    prefix: str,
    author: str,
) -> Path:
    """
    在 ``dir_path`` 下创建 Blog README.md.

    自动生成 ``blog_id``, 拼接 ``本文链接``, ``更新时间`` 设为当天.

    :param dir_path: 目标目录 (会自动 mkdir).
    :param h1: H1 标题.
    :param domain: R2 公开域名.
    :param prefix: R2 prefix.
    :param author: 作者名.
    :returns: 写入的 README.md 路径.
    :raises FileExistsError: README.md 已存在.
    """
    readme = dir_path / "README.md"
    if readme.exists():
        raise FileExistsError(f"README.md already exists: {readme}")
    blog_id = new_blog_id()
    link_url = build_blog_url(blog_id=blog_id, domain=domain, prefix=prefix)
    doc = BlogDoc(
        metadata=BlogMetadata(blog_id=_valid_field(blog_id)),
        prop=BlogProperty(
            h1=_valid_field(h1),
            author=_valid_field(author),
            update_at=_valid_field(date.today()),
            link=_valid_link_field(link_url),
        ),
    )
    content = emit_blog(doc)
    dir_path.mkdir(parents=True, exist_ok=True)
    readme.write_text(content, encoding="utf-8")
    return readme

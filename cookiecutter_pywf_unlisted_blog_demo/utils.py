# -*- coding: utf-8 -*-

"""
纯函数工具集: ``blog_id`` 的随机生成与 charset/长度校验, 公开 URL 的拼接.

设计参见 ``docs/blog-publishing-system-design.md`` 第 5, 6 节.

**这个模块刻意保持简单**: 只放纯计算 (无 I/O / 无解析), 不放任何文件读写或文档
结构理解逻辑. 那些去 :mod:`.blog_md` (文档 parse/render) 和 :mod:`.builder`
(构建判定与流水线). 这样的分层让上层模块可以放心组合, 也让单测保持轻.
"""

from __future__ import annotations

import typing as T
import secrets

from .constants import BLOG_ID_CHARSET
from .constants import BLOG_ID_LENGTH


_BLOG_ID_CHARSET_SET = frozenset(BLOG_ID_CHARSET)


def new_blog_id(
    length: int = BLOG_ID_LENGTH,
    charset: str = BLOG_ID_CHARSET,
) -> str:
    """
    生成一个随机的 blog_id.

    默认 16 字符长度, 取自 57 字符的字符集, 熵约 93.3 bits.
    """
    return "".join(secrets.choice(charset) for _ in range(length))


def is_valid_blog_id(
    blog_id: T.Any,
    length: int = BLOG_ID_LENGTH,
) -> bool:
    """校验 ``blog_id`` 是否符合规范: 长度匹配且每个字符都在 charset 内."""
    if not isinstance(blog_id, str):
        return False
    if len(blog_id) != length:
        return False
    return all(ch in _BLOG_ID_CHARSET_SET for ch in blog_id)


def build_blog_url(
    blog_id: str,
    domain: str,
    prefix: str,
    with_index_html: bool = True,
) -> str:
    """
    根据 ``blog_id``, ``domain``, ``prefix`` 拼出博客的公开 URL.

    :param with_index_html: 默认 True 拼到 ``.../<blog_id>/index.html``;
        False 时拼到 ``.../<blog_id>/`` 结尾.
    """
    domain = domain.strip("/")
    prefix = prefix.strip("/")
    tail = "index.html" if with_index_html else ""
    return f"https://{domain}/{prefix}/{blog_id}/{tail}"

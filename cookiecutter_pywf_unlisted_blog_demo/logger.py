# -*- coding: utf-8 -*-

"""
共享的 logger, 只依赖标准库 :mod:`logging`.

输出**重定向到 stderr**: CLI 端把 ``stdout`` 严格作为结果通道
(``json.dumps`` 输出), verbose 中间日志和 JSON 结果在 shell 层完全分离:

- ``ubdemo <cmd> --verbose --no-print-json``: stdout 干净, 人眼看 stderr.
- ``ubdemo <cmd> > out.json``: stdout 重定向到文件, stderr 还在终端可见.
- ``ubdemo <cmd> 2>/dev/null | jq``: 把 stderr 扔了, stdout 给 jq 解析.
"""

from __future__ import annotations

import typing as T
import contextlib
import logging
import sys

from .paths import PACKAGE_NAME

#: :meth:`BlogLogger.ruler` 输出的分隔线总宽度.
RULER_LENGTH = 80


class BlogLogger:
    """
    对 :class:`logging.Logger` 的一层薄封装, 提供 ``info`` / ``ruler`` /
    ``disabled`` 三个方法, 批处理函数用它打印中间过程.
    """

    def __init__(self, name: str):
        self._logger = logging.getLogger(name)
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        handler = logging.StreamHandler(stream=sys.stderr)
        handler.setFormatter(logging.Formatter("%(message)s"))
        self._logger.handlers = [handler]

    def info(self, msg: str) -> None:
        """打印一行消息."""
        self._logger.info(msg)

    def ruler(self, msg: str, char: str = "-") -> None:
        """打印一条居中带标题的分隔线, 例如 ``------ title ------``."""
        text = f" {msg} "
        if len(text) >= RULER_LENGTH:
            self._logger.info(text.strip())
            return
        left = (RULER_LENGTH - len(text)) // 2
        right = RULER_LENGTH - len(text) - left
        self._logger.info(f"{char * left}{text}{char * right}")

    @contextlib.contextmanager
    def disabled(self, disable: bool = True) -> T.Iterator[None]:
        """在 ``with`` 块内临时关闭输出; ``disable=False`` 时什么都不做."""
        if not disable:
            yield
            return
        previous = self._logger.disabled
        self._logger.disabled = True
        try:
            yield
        finally:
            self._logger.disabled = previous


#: 全包共享的 logger 实例.
logger = BlogLogger(name=PACKAGE_NAME)

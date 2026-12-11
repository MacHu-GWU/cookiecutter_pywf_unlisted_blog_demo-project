# -*- coding: utf-8 -*-

"""
Shared logger, built on the standard library :mod:`logging` only.

Output goes **to stderr**: the CLI keeps ``stdout`` strictly as the result channel
(``json.dumps`` output), so verbose progress logs and JSON results are fully
separated at the shell level:

- ``ulblog <cmd> --verbose --no-print-json``: stdout stays clean; read stderr.
- ``ulblog <cmd> > out.json``: stdout goes to the file, stderr stays on the terminal.
- ``ulblog <cmd> 2>/dev/null | jq``: stderr is dropped, jq parses stdout.
"""

from __future__ import annotations

import typing as T
import contextlib
import logging
import sys

from .paths import PACKAGE_NAME

#: Total width of the ruler line printed by :meth:`BlogLogger.ruler`.
RULER_LENGTH = 80


class BlogLogger:
    """
    Thin wrapper around :class:`logging.Logger` with three methods, ``info``,
    ``ruler`` and ``disabled``, that batch functions use to print progress.
    """

    def __init__(self, name: str):
        self._logger = logging.getLogger(name)
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        handler = logging.StreamHandler(stream=sys.stderr)
        handler.setFormatter(logging.Formatter("%(message)s"))
        self._logger.handlers = [handler]

    def info(self, msg: str) -> None:
        """Print one line of message."""
        self._logger.info(msg)

    def ruler(self, msg: str, char: str = "-") -> None:
        """Print a ruler with a centered title, e.g. ``------ title ------``."""
        text = f" {msg} "
        if len(text) >= RULER_LENGTH:
            self._logger.info(text.strip())
            return
        left = (RULER_LENGTH - len(text)) // 2
        right = RULER_LENGTH - len(text) - left
        self._logger.info(f"{char * left}{text}{char * right}")

    @contextlib.contextmanager
    def disabled(self, disable: bool = True) -> T.Iterator[None]:
        """Silence output inside the ``with`` block; do nothing if ``disable=False``."""
        if not disable:
            yield
            return
        previous = self._logger.disabled
        self._logger.disabled = True
        try:
            yield
        finally:
            self._logger.disabled = previous


#: Logger instance shared by the whole package.
logger = BlogLogger(name=PACKAGE_NAME)

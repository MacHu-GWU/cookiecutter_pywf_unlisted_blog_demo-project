# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.logger import RULER_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.logger import BlogLogger


def test_info_goes_to_stderr(capsys):
    """日志只写 stderr, stdout 留给 CLI 的 JSON 结果."""
    log = BlogLogger(name="test_info_goes_to_stderr")
    log.info("hello")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "hello\n"


def test_ruler(capsys):
    log = BlogLogger(name="test_ruler")
    log.ruler("title")
    line = capsys.readouterr().err.rstrip("\n")
    assert len(line) == RULER_LENGTH
    assert " title " in line
    assert line.startswith("-") and line.endswith("-")


def test_ruler_long_message(capsys):
    log = BlogLogger(name="test_ruler_long_message")
    log.ruler("x" * (RULER_LENGTH + 5))
    assert capsys.readouterr().err == "x" * (RULER_LENGTH + 5) + "\n"


def test_disabled(capsys):
    log = BlogLogger(name="test_disabled")
    with log.disabled(disable=True):
        log.info("hidden")
    log.info("shown")
    with log.disabled(disable=False):
        log.info("also shown")
    assert capsys.readouterr().err == "shown\nalso shown\n"


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.logger",
        preview=False,
    )

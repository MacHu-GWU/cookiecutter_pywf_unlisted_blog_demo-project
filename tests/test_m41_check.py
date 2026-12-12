# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m41_check`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m41_check import check_blogs
from cookiecutter_pywf_unlisted_blog_demo.m41_check import check_groups
from cookiecutter_pywf_unlisted_blog_demo.m41_check import check_subgroups
from cookiecutter_pywf_unlisted_blog_demo.m41_check import collect_date_problems
from cookiecutter_pywf_unlisted_blog_demo.m41_check import DocCheck
from pathlib import Path

from datetime import date

from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.m31_scanner import list_blogs
from cookiecutter_pywf_unlisted_blog_demo.m31_scanner import list_groups
from cookiecutter_pywf_unlisted_blog_demo.m31_scanner import list_subgroups
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_blog
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_subgroup


TODAY = date(2026, 12, 11)


def _meta(created: str, updated: str):
    text = f'---\ncreated_at: "{created}"\nupdated_at: "{updated}"\n---\n\n# T\n'
    return parse_blog(text).metadata


class TestCollectDateProblems:
    def test_ok(self):
        assert collect_date_problems(_meta("2026-01-01", "2026-12-11"), TODAY) == []

    def test_updated_before_created(self):
        problems = collect_date_problems(_meta("2026-12-01", "2026-01-01"), TODAY)
        assert problems == [
            "updated_at: INVALID — 2026-01-01 is earlier than created_at 2026-12-01"
        ]

    def test_future(self):
        problems = collect_date_problems(_meta("2026-12-12", "2027-01-01"), TODAY)
        assert problems == [
            "created_at: INVALID — 2026-12-12 is in the future",
            "updated_at: INVALID — 2027-01-01 is in the future",
        ]

    def test_invalid_dates_are_left_to_the_field_check(self):
        assert collect_date_problems(_meta("x", "y"), TODAY) == []

    def test_default_today(self):
        assert collect_date_problems(_meta("2000-01-01", "2000-01-02")) == []


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_check_each_level(tmp_path):
    blogs = tmp_path / "blogs"
    _write(blogs / "g" / "README.md", "# G\n\nBody.\n")
    _write(blogs / "bad" / "README.md", "no h1\n")
    good = init_subgroup(blogs / "g" / "sg", h1="SG", description="d")
    _write(good.parent / "01-ok" / "README.md", "")
    ok = init_blog(good.parent / "02-ok", h1="Ok", author="A", description="d")
    ok.write_text(ok.read_text("utf-8") + "\nBody.\n", "utf-8")
    late = init_blog(good.parent / "03-late", h1="Late", author="A", description="d")
    text = late.read_text("utf-8")
    late.write_text(
        text.replace("updated_at:", "updated_at: 1999-01-01\n_old:"), "utf-8"
    )

    groups = check_groups(list_groups(dir_blogs=blogs, valid_only=False))
    assert [(c.index, Path(c.path).name) for c in groups] == [(1, "bad")]
    assert all(isinstance(c, DocCheck) and c.problems for c in groups)

    subgroups = check_subgroups(list_subgroups(dir_blogs=blogs, valid_only=False))
    # A new subgroup has no body yet.
    assert [c.problems for c in subgroups] == [["prop.body: MISSING"]]

    blogs_failed = check_blogs(list_blogs(dir_blogs=blogs, valid_only=False))
    names = [Path(c.path).name for c in blogs_failed]
    assert "01-ok" in names and "03-late" in names and "02-ok" not in names


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m41_check",
        preview=False,
    )

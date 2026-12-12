# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.freshness import collect_date_problems
from cookiecutter_pywf_unlisted_blog_demo.freshness import find_stale_updated_at

import subprocess
from datetime import date
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo import freshness
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog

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


def _blog(updated: str, body: str) -> str:
    return (
        "---\nblog_id: E3Wq8VmFdVcSgCCU\n"
        f'created_at: "2026-01-01"\nupdated_at: "{updated}"\n---\n\n# T\n\n{body}\n'
    )


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def _repo(tmp_path: Path) -> tuple[Path, Path, Path]:
    """A git repo with one committed blog and one committed subgroup README."""
    repo = tmp_path / "repo"
    blog = repo / "blogs" / "g" / "sg" / "01-post" / "README.md"
    sg = repo / "blogs" / "g" / "sg" / "README.md"
    blog.parent.mkdir(parents=True)
    blog.write_text(_blog("2026-01-01", "Body."), encoding="utf-8")
    sg.write_text(
        "---\nblog_id: ABCDEFGHJKMNPQRS\n---\n\n# S\n\nA.\n", encoding="utf-8"
    )
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    return repo / "blogs", blog, sg


class TestFindStaleUpdatedAt:
    def test_body_changed_without_updated_at(self, tmp_path):
        dir_blogs, blog, sg = _repo(tmp_path)
        blog.write_text(_blog("2026-01-01", "New body."), encoding="utf-8")
        sg.write_text(sg.read_text("utf-8") + "B.\n", encoding="utf-8")
        assert [p.name for p in find_stale_updated_at(dir_blogs)] == ["README.md"]
        assert find_stale_updated_at(dir_blogs)[0].parent.name == "01-post"

    def test_updated_at_bumped(self, tmp_path):
        dir_blogs, blog, _ = _repo(tmp_path)
        blog.write_text(_blog("2026-02-01", "New body."), encoding="utf-8")
        assert find_stale_updated_at(dir_blogs) == []

    def test_only_front_matter_changed(self, tmp_path):
        dir_blogs, blog, _ = _repo(tmp_path)
        blog.write_text(
            _blog("2026-01-01", "Body.").replace(
                "---\n\n# T", 'description: "d"\n---\n\n# T'
            ),
            encoding="utf-8",
        )
        assert find_stale_updated_at(dir_blogs) == []

    def test_untracked_and_unchanged(self, tmp_path):
        dir_blogs, _, _ = _repo(tmp_path)
        new = dir_blogs / "g" / "sg" / "02-new" / "README.md"
        new.parent.mkdir()
        new.write_text(_blog("2026-01-01", "x"), encoding="utf-8")
        assert find_stale_updated_at(dir_blogs) == []

    def test_deleted_file(self, tmp_path):
        dir_blogs, blog, _ = _repo(tmp_path)
        blog.unlink()
        assert find_stale_updated_at(dir_blogs) == []

    def test_not_a_git_repo(self, tmp_path):
        dir_blogs = tmp_path / "blogs"
        dir_blogs.mkdir()
        assert find_stale_updated_at(dir_blogs) == []

    def test_git_missing(self, tmp_path, monkeypatch):
        def _raise(*args, **kwargs):
            raise OSError("no git")

        monkeypatch.setattr(freshness.subprocess, "run", _raise)
        assert find_stale_updated_at(tmp_path) == []

    def test_head_version_unreadable(self, tmp_path, monkeypatch):
        dir_blogs, blog, _ = _repo(tmp_path)
        blog.write_text(_blog("2026-01-01", "New body."), encoding="utf-8")
        real_git = freshness._git

        def _git_no_show(args, cwd):
            return None if args[0] == "show" else real_git(args, cwd)

        monkeypatch.setattr(freshness, "_git", _git_no_show)
        assert find_stale_updated_at(dir_blogs) == []


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.freshness",
        preview=False,
    )

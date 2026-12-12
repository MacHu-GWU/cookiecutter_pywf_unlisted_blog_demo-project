# -*- coding: utf-8 -*-

"""
Tests for ``cookiecutter_pywf_unlisted_blog_demo.m63_repair``: the batch
``blog_id`` repair pipeline.

Every fixture is built under ``tmp_path`` in the three-level layout
``blogs/<group>/<subgroup>/<seq>-<slug>/README.md``.
"""

from cookiecutter_pywf_unlisted_blog_demo.m63_repair import DocLevelEnum
from cookiecutter_pywf_unlisted_blog_demo.m63_repair import DuplicateBlogIdError
from cookiecutter_pywf_unlisted_blog_demo.m63_repair import FieldChange
from cookiecutter_pywf_unlisted_blog_demo.m63_repair import InvalidBlogIdError
from cookiecutter_pywf_unlisted_blog_demo.m63_repair import repair_blog_ids

import pytest
import types
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.m12_ids import is_valid_blog_id
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_subgroup


VALID_ID_1 = "E3Wq8VmFdVcSgCCU"

VALID_ID_2 = "ABCDEFGHJKMNPQRS"

_BLOG_BODY = "\n## Body\n\nSome content.\n"


def _blog_text(
    blog_id_line: str = f"blog_id: {VALID_ID_1}",
    body: str = _BLOG_BODY,
) -> str:
    """A canonical Blog README.md; ``blog_id_line`` is the first front matter line."""
    return (
        "---\n"
        f"{blog_id_line}\n"
        'description: "test"\n'
        'author: "UbdemoAuthor"\n'
        'created_at: "2026-05-01"\n'
        'updated_at: "2026-05-16"\n'
        "---\n"
        "\n"
        "# Test Blog\n" + body
    )


def _subgroup_text(blog_id_line: str = f"blog_id: {VALID_ID_1}") -> str:
    """A canonical SubGroup README.md."""
    return (
        "---\n"
        f"{blog_id_line}\n"
        'description: "a series"\n'
        'created_at: "2026-05-01"\n'
        'updated_at: "2026-05-16"\n'
        "---\n"
        "\n"
        "# Test SubGroup\n"
        "\n"
        "## 文章目录\n"
        "\n"
    )


def _write(dir_blogs: Path, rel: str, content: str) -> Path:
    path = dir_blogs / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _make_dir_blogs(tmp_path: Path) -> Path:
    d = tmp_path / "blogs"
    d.mkdir()
    return d


# ============================================================================
# No changes needed
# ============================================================================


class TestNoOp:
    def test_all_valid_no_update(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(f"blog_id: {VALID_ID_1}"))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(f"blog_id: {VALID_ID_2}"))

        report = repair_blog_ids(dir_blogs=blogs)
        assert report.real_run is False
        assert report.in_scope == 2
        assert report.to_update == []
        assert report.blog_id_generated_count() == 0

    def test_skips_invalid_names_and_missing_readmes(self, tmp_path):
        """Hidden or badly named dirs, stray files, and missing READMEs are ignored."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, ".hidden/sg/README.md", _subgroup_text("blog_id:"))
        _write(blogs, "bad_name/sg/README.md", _subgroup_text("blog_id:"))
        _write(blogs, "g/.hidden-sg/README.md", _subgroup_text("blog_id:"))
        _write(blogs, "g/notes.md", "x")
        _write(blogs, "g/sg/no-seq-dir/README.md", _blog_text("blog_id:"))
        _write(blogs, "g/sg/notes.md", "x")
        (blogs / "g" / "sg" / "01-empty").mkdir()
        (blogs / "g" / "sg-without-readme" / "01-blog").mkdir(parents=True)
        _write(blogs, "README.md", "# root\n")

        report = repair_blog_ids(dir_blogs=blogs)
        assert report.in_scope == 0
        assert report.to_update == []


# ============================================================================
# Generate missing / invalid IDs
# ============================================================================


class TestGenerateId:
    def test_blog_missing_id(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        path = _write(blogs, "g/sg/01-draft/README.md", _blog_text("blog_id:"))

        report = repair_blog_ids(dir_blogs=blogs)
        assert report.in_scope == 1
        assert report.blog_id_generated_count() == 1
        upd = report.to_update[0]
        assert upd.path == path
        assert upd.level == DocLevelEnum.blog
        assert isinstance(upd.blog_id, FieldChange)
        assert upd.blog_id.old is None
        assert is_valid_blog_id(upd.blog_id.new)

    def test_blog_without_blog_id_key(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        text = '---\ndescription: "x"\n---\n\n# T\n'
        _write(blogs, "g/sg/01-draft/README.md", text)

        report = repair_blog_ids(dir_blogs=blogs)
        assert report.to_update[0].blog_id.old is None

    def test_subgroup_missing_id(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text("blog_id:"))

        report = repair_blog_ids(dir_blogs=blogs)
        assert len(report.to_update) == 1
        upd = report.to_update[0]
        assert upd.level == DocLevelEnum.subgroup
        assert is_valid_blog_id(upd.blog_id.new)

    def test_invalid_id_is_refused(self, tmp_path):
        """An INVALID id is a typo of a published one: never replaced."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/01-bad/README.md", _blog_text("blog_id: 0badid0000000000"))

        with pytest.raises(InvalidBlogIdError) as exc_info:
            repair_blog_ids(dir_blogs=blogs)
        msg = str(exc_info.value)
        assert "'0badid0000000000'" in msg
        assert "01-bad" in msg

    def test_batch_uniqueness(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        for i in range(10):
            _write(blogs, f"g/sg/{i:02d}-draft/README.md", _blog_text("blog_id:"))

        report = repair_blog_ids(dir_blogs=blogs)
        new_ids = [u.blog_id.new for u in report.to_update]
        assert len(new_ids) == 10
        assert len(set(new_ids)) == 10

    def test_collision_with_existing_id(self, tmp_path, monkeypatch):
        """A generated ID that is already taken is drawn again."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(f"blog_id: {VALID_ID_1}"))
        _write(blogs, "g/sg/01-draft/README.md", _blog_text("blog_id:"))

        sequence = iter([VALID_ID_1, VALID_ID_2])
        monkeypatch.setattr(
            "cookiecutter_pywf_unlisted_blog_demo.m63_repair.new_blog_id",
            lambda: next(sequence),
        )

        report = repair_blog_ids(dir_blogs=blogs)
        assert len(report.to_update) == 1
        assert report.to_update[0].blog_id.new == VALID_ID_2

    def test_retries_exhausted_raises(self, tmp_path, monkeypatch):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(f"blog_id: {VALID_ID_1}"))
        _write(blogs, "g/sg/01-draft/README.md", _blog_text("blog_id:"))

        monkeypatch.setattr(
            "cookiecutter_pywf_unlisted_blog_demo.m63_repair.new_blog_id",
            lambda: VALID_ID_1,
        )
        monkeypatch.setattr(
            "cookiecutter_pywf_unlisted_blog_demo.m63_repair._MAX_ID_GENERATION_RETRIES",
            3,
        )
        with pytest.raises(RuntimeError, match="3 retries"):
            repair_blog_ids(dir_blogs=blogs)


# ============================================================================
# Duplicate detection
# ============================================================================


class TestDuplicate:
    def test_duplicate_raises(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        a = _write(blogs, "g/sg/01-a/README.md", _blog_text())
        b = _write(blogs, "g/sg/02-b/README.md", _blog_text())

        with pytest.raises(DuplicateBlogIdError) as ei:
            repair_blog_ids(dir_blogs=blogs)
        msg = str(ei.value)
        assert VALID_ID_1 in msg
        assert a.absolute().as_uri() in msg
        assert b.absolute().as_uri() in msg

    def test_duplicate_across_levels(self, tmp_path):
        """A SubGroup and a Blog sharing a blog_id are caught too."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text())
        _write(blogs, "g/sg/01-blog/README.md", _blog_text())

        with pytest.raises(DuplicateBlogIdError):
            repair_blog_ids(dir_blogs=blogs)

    def test_duplicate_does_not_write(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        a = _write(blogs, "g/sg/01-a/README.md", _blog_text())
        b = _write(blogs, "g/sg/02-b/README.md", _blog_text())
        c = _write(blogs, "g/sg/03-c/README.md", _blog_text("blog_id:"))
        originals = [p.read_text(encoding="utf-8") for p in (a, b, c)]

        with pytest.raises(DuplicateBlogIdError):
            repair_blog_ids(dir_blogs=blogs, real_run=True)
        assert [p.read_text(encoding="utf-8") for p in (a, b, c)] == originals


# ============================================================================
# Dry-run vs real-run
# ============================================================================


class TestDryRunVsRealRun:
    def test_dry_run_does_not_write(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        path = _write(blogs, "g/sg/01-draft/README.md", _blog_text("blog_id:"))
        original = path.read_text(encoding="utf-8")

        report = repair_blog_ids(dir_blogs=blogs, real_run=False)
        assert len(report.to_update) == 1
        assert path.read_text(encoding="utf-8") == original

    def test_real_run_blog_only_blog_id_changes(self, tmp_path):
        """Write-back fills the blog_id and leaves every other byte alone."""
        blogs = _make_dir_blogs(tmp_path)
        path = _write(blogs, "g/sg/01-draft/README.md", _blog_text("blog_id:"))

        report = repair_blog_ids(dir_blogs=blogs, real_run=True)
        assert report.real_run is True
        new_id = report.to_update[0].blog_id.new
        content = path.read_text(encoding="utf-8")
        assert content == _blog_text(f"blog_id: {new_id}")
        assert parse_blog(content).metadata.blog_id.value == new_id

    def test_real_run_subgroup_only_blog_id_changes(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        path = _write(blogs, "g/sg/README.md", _subgroup_text("blog_id:"))

        report = repair_blog_ids(dir_blogs=blogs, real_run=True)
        new_id = report.to_update[0].blog_id.new
        content = path.read_text(encoding="utf-8")
        assert content == _subgroup_text(f"blog_id: {new_id}")
        doc = parse_subgroup(content)
        assert doc.metadata.blog_id.value == new_id
        assert doc.prop.toc.is_valid

    def test_real_run_invalid_id_writes_nothing(self, tmp_path):
        """One INVALID id stops the run: not even MISSING ids are filled."""
        blogs = _make_dir_blogs(tmp_path)
        bad = _write(blogs, "g/sg/01-bad/README.md", _blog_text("blog_id: bad"))
        missing = _write(blogs, "g/sg/02-new/README.md", _blog_text("blog_id:"))
        before = {bad: bad.read_text("utf-8"), missing: missing.read_text("utf-8")}

        with pytest.raises(InvalidBlogIdError):
            repair_blog_ids(dir_blogs=blogs, real_run=True)
        assert {p: p.read_text("utf-8") for p in before} == before

    def test_real_run_preserves_body(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        body = "\n## Body\n\n```python\nx = 1\n```\n"
        text = _blog_text("blog_id:", body=body)
        path = _write(blogs, "g/sg/01-draft/README.md", text)

        repair_blog_ids(dir_blogs=blogs, real_run=True)
        doc = parse_blog(path.read_text(encoding="utf-8"))
        assert doc.prop.body.value == body

    def test_real_run_leaves_valid_files_untouched(self, tmp_path):
        """A file with a VALID blog_id is not rewritten, even if not canonical."""
        blogs = _make_dir_blogs(tmp_path)
        text = f"---\nblog_id: {VALID_ID_2}\ndescription: unquoted\n---\n\n# T\n"
        valid = _write(blogs, "g/sg/01-ok/README.md", text)
        _write(blogs, "g/sg/02-draft/README.md", _blog_text("blog_id:"))

        repair_blog_ids(dir_blogs=blogs, real_run=True)
        assert valid.read_text(encoding="utf-8") == text

    def test_real_run_idempotent(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text("blog_id:"))
        _write(blogs, "g/sg/01-draft/README.md", _blog_text("blog_id:"))

        repair_blog_ids(dir_blogs=blogs, real_run=True)
        report2 = repair_blog_ids(dir_blogs=blogs)
        assert report2.in_scope == 2
        assert report2.to_update == []


# ============================================================================
# Arguments and edge cases
# ============================================================================


class TestEdgeCases:
    def test_nonexistent_dir_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            repair_blog_ids(dir_blogs=tmp_path / "nope")

    def test_empty_dir_blogs(self, tmp_path):
        report = repair_blog_ids(dir_blogs=_make_dir_blogs(tmp_path))
        assert report.in_scope == 0
        assert report.to_update == []

    def test_default_dir_blogs(self, tmp_path, monkeypatch):
        """With no ``dir_blogs``, the path comes from ``path_enum.dir_blogs``."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/01-draft/README.md", _blog_text("blog_id:"))
        monkeypatch.setattr(
            "cookiecutter_pywf_unlisted_blog_demo.m63_repair.path_enum",
            types.SimpleNamespace(dir_blogs=blogs),
        )
        report = repair_blog_ids()
        assert report.in_scope == 1

    def test_verbose(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text())
        _write(blogs, "g/sg/01-draft/README.md", _blog_text("blog_id:"))
        report = repair_blog_ids(dir_blogs=blogs, real_run=True, verbose=True)
        assert report.blog_id_generated_count() == 1

    def test_mixed_subgroup_and_blog(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text("blog_id:"))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(f"blog_id: {VALID_ID_1}"))
        _write(blogs, "g/sg/02-blog/README.md", _blog_text("blog_id:"))

        report = repair_blog_ids(dir_blogs=blogs)
        assert report.in_scope == 3
        assert [u.level for u in report.to_update] == [
            DocLevelEnum.subgroup,
            DocLevelEnum.blog,
        ]
        assert report.blog_id_generated_count() == 2


class TestUnreadableFrontMatter:
    def test_unreadable_front_matter_is_skipped(self, tmp_path):
        """A README whose front matter is not valid YAML is reported and never rewritten."""
        blogs = tmp_path / "blogs"
        readme = blogs / "g" / "sg" / "01-blog" / "README.md"
        readme.parent.mkdir(parents=True)
        text = '---\nblog_id:\ndescription: a: b\nauthor: "A"\n---\n\n# T\n\nBody.\n'
        readme.write_text(text, encoding="utf-8")
        report = repair_blog_ids(dir_blogs=blogs, real_run=True)
        assert report.unreadable == [readme]
        assert report.to_update == []
        assert readme.read_text(encoding="utf-8") == text


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m63_repair",
        preview=False,
    )

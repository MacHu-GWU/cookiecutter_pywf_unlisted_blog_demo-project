# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.repair`` — blog_id / link 批量修复管线.

所有 fixture 都在 ``tmp_path`` 下造, 使用规范的三层目录结构:
``blogs/<group>/<subgroup>/<seq>-<slug>/README.md``.
"""

from pathlib import Path

import pytest

from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup
from cookiecutter_pywf_unlisted_blog_demo.repair import DocLevelEnum
from cookiecutter_pywf_unlisted_blog_demo.repair import DuplicateBlogIdError
from cookiecutter_pywf_unlisted_blog_demo.repair import repair_blog_ids
from cookiecutter_pywf_unlisted_blog_demo.utils import is_valid_blog_id


DOMAIN = "example.com"
PREFIX = "blogs"
VALID_ID_1 = "E3Wq8VmFdVcSgCCU"
VALID_ID_2 = "ABCDEFGHJKMNPQRS"


def _link_for(blog_id: str) -> str:
    return f"https://{DOMAIN}/{PREFIX}/{blog_id}/index.html"


def _blog_text(blog_id: str, link: str | None = None) -> str:
    """完整的 Blog README.md."""
    if link is None:
        link = _link_for(blog_id)
    return (
        f"---\n"
        f"blog_id: {blog_id}\n"
        f"---\n"
        f"\n"
        f"# Test Blog\n"
        f"\n"
        f"> - **主题**: test\n"
        f"> - **作者**: UbdemoAuthor\n"
        f"> - **更新时间**: 2026-05-16\n"
        f"> - **本文链接**: [{link}]({link})\n"
        f"\n---\n\n## Body\n\nSome content.\n"
    )


def _subgroup_text(blog_id: str, link: str | None = None) -> str:
    """完整的 SubGroup README.md."""
    if link is None:
        link = _link_for(blog_id)
    return (
        f"---\n"
        f"blog_id: {blog_id}\n"
        f"---\n"
        f"\n"
        f"# Test SubGroup\n"
        f"\n"
        f"> - **更新时间**: 2026-05-16\n"
        f"> - **本文链接**: [{link}]({link})\n"
        f"\n## 文章目录\n\n"
    )


def _blog_missing_id() -> str:
    """Blog with empty frontmatter (no blog_id)."""
    return (
        "---\n"
        "---\n"
        "\n"
        "# New Blog\n"
        "\n"
        "> - **主题**: new\n"
        "> - **作者**: UbdemoAuthor\n"
        "> - **更新时间**: 2026-05-16\n"
        "\n---\n\n## Body\n"
    )


def _subgroup_missing_id() -> str:
    """SubGroup with empty frontmatter (no blog_id)."""
    return (
        "---\n---\n\n# New SubGroup\n\n> - **更新时间**: 2026-05-16\n\n## 文章目录\n\n"
    )


def _write(dir_blogs: Path, rel: str, content: str) -> Path:
    path = dir_blogs / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _make_dir_blogs(tmp_path: Path) -> Path:
    """Create and return a blogs/ dir under tmp_path."""
    d = tmp_path / "blogs"
    d.mkdir()
    return d


# ============================================================================
# Happy path — no changes needed
# ============================================================================


class TestNoOp:
    def test_all_valid_no_update(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_1))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_2))

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert report.in_scope == 2
        assert report.to_update == []
        assert report.blog_id_generated_count() == 0
        assert report.link_updated_count() == 0


# ============================================================================
# Generate missing IDs
# ============================================================================


class TestGenerateMissingId:
    def test_blog_missing_id(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        path = _write(blogs, "g/sg/01-draft/README.md", _blog_missing_id())

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert report.in_scope == 1
        assert len(report.to_update) == 1

        upd = report.to_update[0]
        assert upd.path == path
        assert upd.level == DocLevelEnum.blog
        assert upd.blog_id is not None
        assert upd.blog_id.old is None
        assert is_valid_blog_id(upd.blog_id.new)
        assert upd.link is not None
        assert upd.link.new == _link_for(upd.blog_id.new)

    def test_subgroup_missing_id(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_missing_id())

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert len(report.to_update) == 1
        upd = report.to_update[0]
        assert upd.level == DocLevelEnum.subgroup
        assert upd.blog_id is not None
        assert is_valid_blog_id(upd.blog_id.new)

    def test_invalid_id_is_regenerated(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        bad_text = (
            "---\n"
            "blog_id: 0badid0000000000\n"
            "---\n\n# Test\n\n> - **主题**: x\n> - **作者**: UbdemoAuthor\n"
            "> - **更新时间**: 2026-05-16\n"
        )
        _write(blogs, "g/sg/01-bad/README.md", bad_text)

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert len(report.to_update) == 1
        upd = report.to_update[0]
        assert upd.blog_id is not None
        assert upd.blog_id.old == "0badid0000000000"
        assert upd.blog_id.new != "0badid0000000000"

    def test_batch_uniqueness(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        for i in range(10):
            _write(blogs, f"g/sg/{i:02d}-draft/README.md", _blog_missing_id())

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        new_ids = [u.blog_id.new for u in report.to_update]
        assert len(new_ids) == 10
        assert len(set(new_ids)) == 10

    def test_collision_with_existing_id(self, tmp_path, monkeypatch):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_1))
        _write(blogs, "g/sg/01-draft/README.md", _blog_missing_id())

        sequence = iter([VALID_ID_1, VALID_ID_2])
        monkeypatch.setattr(
            "cookiecutter_pywf_unlisted_blog_demo.repair.new_blog_id",
            lambda: next(sequence),
        )

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        blog_updates = [u for u in report.to_update if u.level == DocLevelEnum.blog]
        assert len(blog_updates) == 1
        assert blog_updates[0].blog_id.new == VALID_ID_2


# ============================================================================
# Link update
# ============================================================================


class TestLinkUpdate:
    def test_wrong_link_blog(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        wrong = "https://wrong.example.com/x/index.html"
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_1, link=wrong))

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert len(report.to_update) == 1
        upd = report.to_update[0]
        assert upd.blog_id is None
        assert upd.link.old == wrong
        assert upd.link.new == _link_for(VALID_ID_1)

    def test_wrong_link_subgroup(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        wrong = "https://wrong.example.com/x/index.html"
        _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_1, link=wrong))

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert len(report.to_update) == 1
        upd = report.to_update[0]
        assert upd.blog_id is None
        assert upd.link.new == _link_for(VALID_ID_1)

    def test_correct_link_no_change(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_1))
        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert report.to_update == []


# ============================================================================
# Duplicate detection
# ============================================================================


class TestDuplicate:
    def test_duplicate_raises(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        a = _write(blogs, "g/sg/01-a/README.md", _blog_text(VALID_ID_1))
        b = _write(blogs, "g/sg/02-b/README.md", _blog_text(VALID_ID_1))

        with pytest.raises(DuplicateBlogIdError) as ei:
            repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        msg = str(ei.value)
        assert VALID_ID_1 in msg
        assert a.absolute().as_uri() in msg
        assert b.absolute().as_uri() in msg

    def test_duplicate_across_levels(self, tmp_path):
        """SubGroup and Blog sharing the same blog_id should also be caught."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_1))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_1))

        with pytest.raises(DuplicateBlogIdError):
            repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)

    def test_duplicate_does_not_write(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        a = _write(blogs, "g/sg/01-a/README.md", _blog_text(VALID_ID_1))
        b = _write(blogs, "g/sg/02-b/README.md", _blog_text(VALID_ID_1))
        orig_a = a.read_text(encoding="utf-8")
        orig_b = b.read_text(encoding="utf-8")

        with pytest.raises(DuplicateBlogIdError):
            repair_blog_ids(
                domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs, real_run=True
            )
        assert a.read_text(encoding="utf-8") == orig_a
        assert b.read_text(encoding="utf-8") == orig_b


# ============================================================================
# Dry-run vs real-run
# ============================================================================


class TestDryRunVsRealRun:
    def test_dry_run_does_not_write(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        path = _write(blogs, "g/sg/01-draft/README.md", _blog_missing_id())
        original = path.read_text(encoding="utf-8")

        report = repair_blog_ids(
            domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs, real_run=False
        )
        assert len(report.to_update) == 1
        assert path.read_text(encoding="utf-8") == original

    def test_real_run_blog_roundtrip(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        path = _write(blogs, "g/sg/01-draft/README.md", _blog_missing_id())

        report = repair_blog_ids(
            domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs, real_run=True
        )
        new_id = report.to_update[0].blog_id.new

        content = path.read_text(encoding="utf-8")
        doc = parse_blog(content)
        assert doc.metadata.blog_id.is_valid
        assert doc.metadata.blog_id.value == new_id
        assert doc.prop.link.is_valid
        assert doc.prop.link.value.url == _link_for(new_id)

    def test_real_run_subgroup_roundtrip(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        path = _write(blogs, "g/sg/README.md", _subgroup_missing_id())

        report = repair_blog_ids(
            domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs, real_run=True
        )
        new_id = report.to_update[0].blog_id.new

        content = path.read_text(encoding="utf-8")
        doc = parse_subgroup(content)
        assert doc.metadata.blog_id.is_valid
        assert doc.metadata.blog_id.value == new_id
        assert doc.prop.link.is_valid
        assert doc.prop.link.value.url == _link_for(new_id)

    def test_real_run_preserves_body(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        text = (
            "---\n---\n\n# Title\n\n> - **主题**: x\n> - **作者**: UbdemoAuthor\n"
            "> - **更新时间**: 2026-05-16\n"
            "\n---\n\n## Body\n\n```python\nx = 1\n```\n"
        )
        path = _write(blogs, "g/sg/01-draft/README.md", text)

        repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs, real_run=True)
        doc = parse_blog(path.read_text(encoding="utf-8"))
        assert "```python" in doc.prop.body.value
        assert "x = 1" in doc.prop.body.value

    def test_real_run_idempotent(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/01-draft/README.md", _blog_missing_id())

        repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs, real_run=True)
        report2 = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert report2.to_update == []


# ============================================================================
# Edge cases
# ============================================================================


class TestEdgeCases:
    def test_nonexistent_dir_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=tmp_path / "nope")

    def test_empty_dir_blogs(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert report.in_scope == 0
        assert report.to_update == []

    def test_mixed_subgroup_and_blog(self, tmp_path):
        """Both subgroup (missing id) and blog (valid id + wrong link) in one run."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_missing_id())
        wrong_link = "https://wrong.com/x/index.html"
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_1, link=wrong_link))

        report = repair_blog_ids(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs)
        assert report.in_scope == 2
        assert len(report.to_update) == 2

        sg_updates = [u for u in report.to_update if u.level == DocLevelEnum.subgroup]
        blog_updates = [u for u in report.to_update if u.level == DocLevelEnum.blog]
        assert len(sg_updates) == 1
        assert sg_updates[0].blog_id is not None
        assert len(blog_updates) == 1
        assert blog_updates[0].blog_id is None
        assert blog_updates[0].link is not None


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.repair",
        preview=False,
    )

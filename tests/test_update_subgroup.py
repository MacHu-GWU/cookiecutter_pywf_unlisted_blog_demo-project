# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.update_subgroup`` — SubGroup 文章目录批量更新.

所有 fixture 都在 ``tmp_path`` 下造, 使用规范的三层目录结构:
``blogs/<group>/<subgroup>/<seq>-<slug>/README.md``.
"""

from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.cli import _normalize_str_list
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup
from cookiecutter_pywf_unlisted_blog_demo.update_subgroup import update_all_subgroups


DOMAIN = "example.com"
PREFIX = "blogs"
VALID_ID_SG = "E3Wq8VmFdVcSgCCU"
VALID_ID_B1 = "ABCDEFGHJKMNPQRS"
VALID_ID_B2 = "TVWXYZ234567890a"


def _link_for(blog_id: str) -> str:
    return f"https://{DOMAIN}/{PREFIX}/{blog_id}/index.html"


def _subgroup_text(blog_id: str, link: str | None = None, toc: str = "") -> str:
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
        f"\n## 文章目录\n"
        f"\n{toc}"
    )


def _blog_text(blog_id: str, h1: str = "Test Blog", link: str | None = None) -> str:
    """完整的 Blog README.md."""
    if link is None:
        link = _link_for(blog_id)
    return (
        f"---\n"
        f"blog_id: {blog_id}\n"
        f"---\n"
        f"\n"
        f"# {h1}\n"
        f"\n"
        f"> - **主题**: test\n"
        f"> - **作者**: UbdemoAuthor\n"
        f"> - **更新时间**: 2026-05-16\n"
        f"> - **本文链接**: [{link}]({link})\n"
        f"\n---\n\n## Body\n\nSome content.\n"
    )


def _blog_missing_link() -> str:
    """Blog without frontmatter (no blog_id, no link)."""
    return (
        "---\n"
        "---\n"
        "\n"
        "# Incomplete Blog\n"
        "\n"
        "> - **主题**: new\n"
        "> - **作者**: UbdemoAuthor\n"
        "> - **更新时间**: 2026-05-16\n"
        "\n---\n\n## Body\n"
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
# 基本功能
# ============================================================================


class TestBasic:
    def test_empty_dir_blogs(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        report = update_all_subgroups(dir_blogs=blogs)
        assert report.real_run is False
        assert len(report.items) == 0
        assert report.updated_count == 0
        assert report.unchanged_count == 0

    def test_subgroup_with_blogs_updates_toc(self, tmp_path):
        """SubGroup 的 toc 应该被更新为包含其下所有 Blog 的链接."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog-a/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))
        _write(blogs, "g/sg/02-blog-b/README.md", _blog_text(VALID_ID_B2, h1="Blog B"))

        report = update_all_subgroups(dir_blogs=blogs)
        assert report.real_run is False
        assert len(report.items) == 1
        assert report.items[0].blog_count == 2
        assert report.items[0].changed is True

    def test_subgroup_no_blogs(self, tmp_path):
        """SubGroup 没有 Blog 时, toc 应该为空列表."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))

        report = update_all_subgroups(dir_blogs=blogs)
        assert len(report.items) == 1
        assert report.items[0].blog_count == 0


# ============================================================================
# Dry-run vs real-run
# ============================================================================


class TestDryRunVsRealRun:
    def test_dry_run_does_not_write(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))
        original = sg_path.read_text(encoding="utf-8")

        report = update_all_subgroups(dir_blogs=blogs, real_run=False)
        assert report.updated_count == 1
        assert sg_path.read_text(encoding="utf-8") == original

    def test_real_run_writes_toc(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        report = update_all_subgroups(dir_blogs=blogs, real_run=True)
        assert report.updated_count == 1

        # 验证写回后 toc 包含 Blog A
        content = sg_path.read_text(encoding="utf-8")
        doc = parse_subgroup(content)
        assert doc.prop.toc.is_valid
        assert len(doc.prop.toc.value) == 1
        assert doc.prop.toc.value[0].title == "Blog A"
        assert doc.prop.toc.value[0].url == _link_for(VALID_ID_B1)

    def test_real_run_multiple_blogs(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog-a/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))
        _write(blogs, "g/sg/02-blog-b/README.md", _blog_text(VALID_ID_B2, h1="Blog B"))

        update_all_subgroups(dir_blogs=blogs, real_run=True)

        doc = parse_subgroup(sg_path.read_text(encoding="utf-8"))
        assert len(doc.prop.toc.value) == 2
        titles = [link.title for link in doc.prop.toc.value]
        assert "Blog A" in titles
        assert "Blog B" in titles


# ============================================================================
# 幂等性
# ============================================================================


class TestIdempotent:
    def test_second_run_unchanged(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        update_all_subgroups(dir_blogs=blogs, real_run=True)
        report2 = update_all_subgroups(dir_blogs=blogs)
        assert report2.updated_count == 0
        assert report2.unchanged_count == 1


# ============================================================================
# 跳过不完整的 Blog
# ============================================================================


class TestSkipIncomplete:
    def test_blog_without_link_skipped(self, tmp_path):
        """Blog 缺少 link 时不应出现在 toc 中."""
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-good/README.md", _blog_text(VALID_ID_B1, h1="Good Blog"))
        _write(blogs, "g/sg/02-bad/README.md", _blog_missing_link())

        update_all_subgroups(dir_blogs=blogs, real_run=True)

        doc = parse_subgroup(sg_path.read_text(encoding="utf-8"))
        assert len(doc.prop.toc.value) == 1
        assert doc.prop.toc.value[0].title == "Good Blog"


# ============================================================================
# 正文保留
# ============================================================================


class TestBodyPreserved:
    def test_body_preserved_across_updates(self, tmp_path):
        """正文里作者自己写的引用块在多次更新之后原样保留."""
        blogs = _make_dir_blogs(tmp_path)
        text = _subgroup_text(VALID_ID_SG).replace(
            "\n## 文章目录\n",
            "\n介绍文字.\n\n> 参考 [某文档](https://example.com/doc)\n\n## 文章目录\n",
        )
        sg_path = _write(blogs, "g/sg/README.md", text)
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        update_all_subgroups(dir_blogs=blogs, real_run=True)
        first = sg_path.read_text(encoding="utf-8")
        update_all_subgroups(dir_blogs=blogs, real_run=True)
        second = sg_path.read_text(encoding="utf-8")

        assert "> 参考 [某文档](https://example.com/doc)" in second
        assert first == second


# ============================================================================
# 多 SubGroup
# ============================================================================


class TestSubGroupsFilter:
    def _two_subgroups(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg1 = _write(blogs, "g/sg1/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg1/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog 1"))
        sg2 = _write(blogs, "g/sg2/README.md", _subgroup_text(VALID_ID_B2))
        _write(
            blogs,
            "g/sg2/01-blog/README.md",
            _blog_text("AAABBBCCCDDDEEE1", h1="Blog 2"),
        )
        return blogs, sg1, sg2

    def test_only_named_subgroup_processed(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)

        report = update_all_subgroups(dir_blogs=blogs, subgroups=["g/sg1"])

        assert len(report.items) == 1
        assert report.items[0].path.parent.name == "sg1"

    def test_unnamed_subgroup_untouched(self, tmp_path):
        blogs, _sg1, sg2 = self._two_subgroups(tmp_path)
        before = sg2.read_text(encoding="utf-8")

        update_all_subgroups(dir_blogs=blogs, subgroups=["g/sg1"], real_run=True)

        assert sg2.read_text(encoding="utf-8") == before

    def test_multiple_names(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)

        report = update_all_subgroups(dir_blogs=blogs, subgroups=["g/sg1", "g/sg2"])

        assert len(report.items) == 2

    def test_none_means_all(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)

        report = update_all_subgroups(dir_blogs=blogs, subgroups=None)

        assert len(report.items) == 2

    def test_typo_reported_as_unmatched(self, tmp_path):
        """名字打错时不能静悄悄地"成功", 必须报出来."""
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)

        report = update_all_subgroups(dir_blogs=blogs, subgroups=["g/sg-typo"])

        assert report.unmatched == ["g/sg-typo"]
        assert len(report.items) == 0

    def test_partial_typo_still_processes_the_good_one(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)

        report = update_all_subgroups(dir_blogs=blogs, subgroups=["g/sg1", "g/nope"])

        assert report.unmatched == ["g/nope"]
        assert len(report.items) == 1

    def test_no_unmatched_when_filter_absent(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)

        report = update_all_subgroups(dir_blogs=blogs)

        assert report.unmatched == []

    def test_bare_group_name_matches_nothing(self, tmp_path):
        """过滤器要的是 ``<group>/<subgroup>`` 全名, 只给 group 名不算数."""
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)

        report = update_all_subgroups(dir_blogs=blogs, subgroups=["g"])

        assert report.unmatched == ["g"]
        assert len(report.items) == 0


# ============================================================================
# CLI 层的多值参数归一化
# ============================================================================


class TestNormalizeStrList:
    def test_none(self):
        assert _normalize_str_list(None) is None

    def test_single_string(self):
        assert _normalize_str_list("a/b") == ["a/b"]

    def test_comma_separated_string(self):
        assert _normalize_str_list("a/b,c/d") == ["a/b", "c/d"]

    def test_whitespace_trimmed(self):
        assert _normalize_str_list(" a/b , c/d ") == ["a/b", "c/d"]

    def test_tuple_from_fire(self):
        assert _normalize_str_list(("a/b", "c/d")) == ["a/b", "c/d"]

    def test_list(self):
        assert _normalize_str_list(["a/b"]) == ["a/b"]

    def test_empty_string_means_no_filter(self):
        assert _normalize_str_list("") is None

    def test_empty_list_means_no_filter(self):
        assert _normalize_str_list([]) is None


# ============================================================================
# 多 SubGroup
# ============================================================================


class TestMultipleSubGroups:
    def test_multiple_subgroups(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg1/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg1/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog 1"))
        _write(blogs, "g/sg2/README.md", _subgroup_text(VALID_ID_B2))
        _write(
            blogs,
            "g/sg2/01-blog/README.md",
            _blog_text("AAABBBCCCDDDEEE1", h1="Blog 2"),
        )

        report = update_all_subgroups(dir_blogs=blogs, real_run=True)
        assert len(report.items) == 2
        assert all(i.blog_count == 1 for i in report.items)


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.update_subgroup",
        preview=False,
    )

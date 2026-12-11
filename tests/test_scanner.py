# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.scanner_v2`` 的 list_groups / list_subgroups.
"""

from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.models import FieldStatusEnum
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_blog_folder_name
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_group_dir
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_group_folder_name
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_h1
from cookiecutter_pywf_unlisted_blog_demo.scanner import list_blogs
from cookiecutter_pywf_unlisted_blog_demo.scanner import list_groups
from cookiecutter_pywf_unlisted_blog_demo.scanner import list_subgroups

_BLOGS_DIR = Path(__file__).parent / "data" / "blogs"

# 排序后的 4 个可见 group 名
_ALL_GROUP_NAMES = [
    "invalid-group",
    "no-readme-group",
    "partial-group",
    "valid-group",
]


# ============================================================================
# 工具函数
# ============================================================================


class TestValidators:
    def test_valid_folder_names(self):
        for name in ["by-role", "ai-engineer", "Topic1", "abc", "A-B-3"]:
            assert is_valid_group_folder_name(name) is True

    def test_invalid_folder_names(self):
        for name in [".hidden", "has spaces", "under_score", "a.b", "café", "a/b", ""]:
            assert is_valid_group_folder_name(name) is False

    def test_is_valid_group_dir(self):
        assert is_valid_group_dir(_BLOGS_DIR / "valid-group") is True
        assert is_valid_group_dir(_BLOGS_DIR / ".hidden-group") is False
        assert is_valid_group_dir(_BLOGS_DIR / "bad_underscore") is False

    def test_valid_blog_folder_names(self):
        for name in ["01-intro", "3-abc", "99-long-slug-name"]:
            assert is_valid_blog_folder_name(name) is True

    def test_invalid_blog_folder_names(self):
        for name in ["abc-no-digit-start", "bad_underscore", ".hidden", "", "01 space"]:
            assert is_valid_blog_folder_name(name) is False

    def test_is_valid_h1_always_true(self):
        for h1 in ["Normal Title", "AI - Future: 2025", "中文", "!@#", ""]:
            assert is_valid_h1(h1) is True


# ============================================================================
# list_groups
# ============================================================================


class TestListGroupsValidOnlyFalse:
    """valid_only=False: 只要有文件夹就返回."""

    def test_returns_all_visible_groups(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        names = [g.group_folder_name for g in result.groups]
        assert names == _ALL_GROUP_NAMES

    def test_hidden_group_excluded(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        names = [g.group_folder_name for g in result.groups]
        assert ".hidden-group" not in names

    def test_no_readme_group_has_missing_doc(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group_folder_name: g for g in result.groups}
        doc = by_name["no-readme-group"].doc
        assert doc.prop.h1.status == FieldStatusEnum.MISSING
        assert doc.prop.body.status == FieldStatusEnum.MISSING

    def test_invalid_group_has_missing_h1(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group_folder_name: g for g in result.groups}
        doc = by_name["invalid-group"].doc
        assert doc.prop.h1.status == FieldStatusEnum.MISSING
        assert doc.prop.body.status == FieldStatusEnum.VALID

    def test_partial_group_body_missing(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group_folder_name: g for g in result.groups}
        doc = by_name["partial-group"].doc
        assert doc.prop.h1.status == FieldStatusEnum.VALID
        assert doc.prop.h1.value == "Data Science"
        assert doc.prop.body.status == FieldStatusEnum.MISSING

    def test_valid_group_all_valid(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group_folder_name: g for g in result.groups}
        doc = by_name["valid-group"].doc
        assert doc.prop.h1.status == FieldStatusEnum.VALID
        assert doc.prop.h1.value == "Software Engineering"
        assert doc.prop.body.status == FieldStatusEnum.VALID


class TestListGroupsValidOnlyTrue:
    """valid_only=True (默认): 只返回全部字段 VALID 的 group."""

    def test_only_valid_group_returned(self):
        result = list_groups(_BLOGS_DIR, valid_only=True)
        names = [g.group_folder_name for g in result.groups]
        assert names == ["valid-group"]

    def test_valid_group_doc_correct(self):
        result = list_groups(_BLOGS_DIR, valid_only=True)
        doc = result.groups[0].doc
        assert doc.prop.h1.value == "Software Engineering"


class TestListGroupsEdgeCases:
    """边界情况."""

    def test_nonexistent_dir_returns_empty(self):
        result = list_groups(Path("/tmp/nonexistent_scanner_v2_test"), valid_only=False)
        assert result.groups == []

    def test_path_is_absolute_string(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        for g in result.groups:
            assert Path(g.path).is_absolute()


# ============================================================================
# list_subgroups
# ============================================================================


class TestListSubGroupsValidOnlyFalse:
    """valid_only=False: 只要有文件夹就返回."""

    def test_returns_all_groups(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        names = [g.group.group_folder_name for g in result.groups]
        assert names == _ALL_GROUP_NAMES

    def test_valid_group_has_all_subgroups(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_names = [sg.subgroup_folder_name for sg in by_name["valid-group"].subgroups]
        assert sg_names == [
            "invalid-subgroup",
            "no-readme-subgroup",
            "partial-subgroup",
            "valid-subgroup",
        ]

    def test_no_readme_subgroup_has_missing_doc(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_by_name = {
            sg.subgroup_folder_name: sg for sg in by_name["valid-group"].subgroups
        }
        doc = sg_by_name["no-readme-subgroup"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.MISSING
        assert doc.prop.h1.status == FieldStatusEnum.MISSING

    def test_invalid_subgroup_all_missing(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_by_name = {
            sg.subgroup_folder_name: sg for sg in by_name["valid-group"].subgroups
        }
        doc = sg_by_name["invalid-subgroup"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.MISSING
        assert doc.prop.h1.status == FieldStatusEnum.MISSING

    def test_partial_subgroup_has_some_valid_some_missing(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_by_name = {
            sg.subgroup_folder_name: sg for sg in by_name["valid-group"].subgroups
        }
        doc = sg_by_name["partial-subgroup"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.VALID
        assert doc.prop.h1.status == FieldStatusEnum.VALID
        assert doc.prop.topic.status == FieldStatusEnum.VALID
        assert doc.prop.update_at.status == FieldStatusEnum.MISSING
        assert doc.prop.link.status == FieldStatusEnum.MISSING
        assert doc.prop.toc.status == FieldStatusEnum.MISSING

    def test_valid_subgroup_all_valid(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_by_name = {
            sg.subgroup_folder_name: sg for sg in by_name["valid-group"].subgroups
        }
        doc = sg_by_name["valid-subgroup"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.VALID
        assert doc.metadata.blog_id.value == "AbCdEfGh23456789"
        assert doc.prop.h1.status == FieldStatusEnum.VALID
        assert doc.prop.topic.status == FieldStatusEnum.VALID
        assert doc.prop.update_at.status == FieldStatusEnum.VALID
        assert doc.prop.link.status == FieldStatusEnum.VALID
        assert doc.prop.body.status == FieldStatusEnum.VALID
        assert doc.prop.toc.status == FieldStatusEnum.VALID
        assert len(doc.prop.toc.value) == 2

    def test_some_subgroup_under_invalid_group_has_invalid_fields(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_by_name = {
            sg.subgroup_folder_name: sg for sg in by_name["invalid-group"].subgroups
        }
        doc = sg_by_name["some-subgroup"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.INVALID
        assert doc.prop.update_at.status == FieldStatusEnum.INVALID
        assert doc.prop.link.status == FieldStatusEnum.INVALID

    def test_empty_subgroup_no_readme(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_names = [
            sg.subgroup_folder_name for sg in by_name["partial-group"].subgroups
        ]
        assert sg_names == ["empty-subgroup"]
        doc = by_name["partial-group"].subgroups[0].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.MISSING


class TestListSubGroupsValidOnlyTrue:
    """valid_only=True (默认): 只返回全部字段 VALID 的 subgroup."""

    def test_only_valid_subgroups_returned(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=True)
        all_sg_names: list[str] = []
        for g in result.groups:
            for sg in g.subgroups:
                all_sg_names.append(sg.subgroup_folder_name)
        assert sorted(all_sg_names) == [
            "another-valid-subgroup",
            "valid-subgroup",
        ]

    def test_valid_subgroup_under_valid_group(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=True)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_names = [sg.subgroup_folder_name for sg in by_name["valid-group"].subgroups]
        assert sg_names == ["valid-subgroup"]

    def test_valid_subgroup_under_no_readme_group(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=True)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_names = [
            sg.subgroup_folder_name for sg in by_name["no-readme-group"].subgroups
        ]
        assert sg_names == ["another-valid-subgroup"]

    def test_groups_with_no_valid_subgroups_still_appear(self):
        """valid_only 过滤的是 subgroup, group 本身不受影响."""
        result = list_subgroups(_BLOGS_DIR, valid_only=True)
        names = [g.group.group_folder_name for g in result.groups]
        assert names == _ALL_GROUP_NAMES


class TestListSubGroupsGroupFilter:
    """groups 参数过滤."""

    def test_filter_single_group(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["valid-group"])
        assert len(result.groups) == 1
        assert result.groups[0].group.group_folder_name == "valid-group"

    def test_filter_multiple_groups(self):
        result = list_subgroups(
            _BLOGS_DIR,
            valid_only=False,
            groups=["valid-group", "no-readme-group"],
        )
        names = [g.group.group_folder_name for g in result.groups]
        assert names == ["no-readme-group", "valid-group"]

    def test_filter_nonexistent_group(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["does-not-exist"])
        assert result.groups == []

    def test_filter_combined_with_valid_only(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=True, groups=["valid-group"])
        assert len(result.groups) == 1
        sg_names = [sg.subgroup_folder_name for sg in result.groups[0].subgroups]
        assert sg_names == ["valid-subgroup"]


class TestSubGroupModelProperties:
    """SubGroup 的 cached_property 测试."""

    def test_subgroup_folder_name(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["valid-group"])
        sg = result.groups[0].subgroups[0]
        assert sg.subgroup_folder_name == "invalid-subgroup"

    def test_group_folder_name(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["valid-group"])
        sg = result.groups[0].subgroups[0]
        assert sg.group_folder_name == "valid-group"

    def test_full_folder_name(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["valid-group"])
        sg = result.groups[0].subgroups[0]
        assert sg.full_folder_name == "valid-group/invalid-subgroup"


class TestListSubGroupsEdgeCases:
    """边界情况."""

    def test_nonexistent_dir_returns_empty(self):
        result = list_subgroups(
            Path("/tmp/nonexistent_scanner_v2_test"), valid_only=False
        )
        assert result.groups == []

    def test_group_none_means_no_filter(self):
        r1 = list_subgroups(_BLOGS_DIR, valid_only=False, groups=None)
        r2 = list_subgroups(_BLOGS_DIR, valid_only=False)
        assert len(r1.groups) == len(r2.groups)


# ============================================================================
# flatten helpers
# ============================================================================


class TestFlatten:
    def test_list_subgroup_result_flatten(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        pairs = result.flatten()
        assert all(len(pair) == 2 for pair in pairs)
        full_names = [sg.full_folder_name for _, sg in pairs]
        assert "valid-group/valid-subgroup" in full_names

    def test_list_blog_result_flatten(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False)
        triples = result.flatten()
        assert all(len(t) == 3 for t in triples)
        blog_names = [b.blog_folder_name for _, _, b in triples]
        assert "01-intro-to-html" in blog_names
        assert "02-css-layouts" in blog_names


# ============================================================================
# list_blogs
# ============================================================================


class TestListBlogsValidOnlyFalse:
    """valid_only=False: 只要有文件夹就返回."""

    def test_returns_all_groups(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False)
        names = [g.group.group_folder_name for g in result.groups]
        assert names == _ALL_GROUP_NAMES

    def test_valid_subgroup_has_all_blogs(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False)
        by_name = {g.group.group_folder_name: g for g in result.groups}
        sg_by_name = {
            sg.subgroup.subgroup_folder_name: sg
            for sg in by_name["valid-group"].subgroups
        }
        blog_names = [b.blog_folder_name for b in sg_by_name["valid-subgroup"].blogs]
        # bad_folder_name excluded (underscore), 4 valid folder names
        assert blog_names == [
            "01-intro-to-html",
            "02-css-layouts",
            "03-no-readme",
            "04-invalid-blog",
        ]

    def test_no_readme_blog_has_missing_doc(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False)
        triples = result.flatten()
        by_blog = {b.blog_folder_name: b for _, _, b in triples}
        doc = by_blog["03-no-readme"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.MISSING
        assert doc.prop.h1.status == FieldStatusEnum.MISSING

    def test_invalid_blog_has_missing_fields(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False)
        triples = result.flatten()
        by_blog = {b.blog_folder_name: b for _, _, b in triples}
        doc = by_blog["04-invalid-blog"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.MISSING
        assert doc.prop.h1.status == FieldStatusEnum.MISSING

    def test_valid_blog_all_valid(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False)
        triples = result.flatten()
        by_blog = {b.blog_folder_name: b for _, _, b in triples}
        doc = by_blog["01-intro-to-html"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.VALID
        assert doc.metadata.blog_id.value == "Tb4kRm7xNcWq2pYh"
        assert doc.prop.h1.value == "Introduction to HTML"
        assert doc.prop.author.value == "Alice"

    def test_blog_under_invalid_group_has_invalid_fields(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False)
        triples = result.flatten()
        by_blog = {b.blog_folder_name: b for _, _, b in triples}
        doc = by_blog["01-some-blog"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.INVALID
        assert doc.prop.update_at.status == FieldStatusEnum.INVALID


class TestListBlogsValidOnlyTrue:
    """valid_only=True (默认): 只返回全部字段 VALID 的 blog."""

    def test_only_valid_blogs_returned(self):
        result = list_blogs(_BLOGS_DIR, valid_only=True)
        triples = result.flatten()
        blog_names = sorted(b.blog_folder_name for _, _, b in triples)
        assert blog_names == ["01-etl-basics", "01-intro-to-html", "02-css-layouts"]

    def test_groups_and_subgroups_still_appear(self):
        """valid_only 只过滤 blog, group/subgroup 始终出现."""
        result = list_blogs(_BLOGS_DIR, valid_only=True)
        group_names = [g.group.group_folder_name for g in result.groups]
        assert group_names == _ALL_GROUP_NAMES


class TestListBlogsSubGroupFilter:
    """subgroups 参数过滤."""

    def test_filter_single_subgroup(self):
        result = list_blogs(
            _BLOGS_DIR,
            valid_only=False,
            subgroups=["valid-group/valid-subgroup"],
        )
        assert len(result.groups) == 1
        assert result.groups[0].group.group_folder_name == "valid-group"
        assert len(result.groups[0].subgroups) == 1
        assert (
            result.groups[0].subgroups[0].subgroup.subgroup_folder_name
            == "valid-subgroup"
        )

    def test_filter_across_groups(self):
        result = list_blogs(
            _BLOGS_DIR,
            valid_only=False,
            subgroups=[
                "valid-group/valid-subgroup",
                "no-readme-group/another-valid-subgroup",
            ],
        )
        group_names = [g.group.group_folder_name for g in result.groups]
        assert group_names == ["no-readme-group", "valid-group"]

    def test_filter_nonexistent_subgroup(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False, subgroups=["does-not/exist"])
        assert result.groups == []

    def test_filter_combined_with_valid_only(self):
        result = list_blogs(
            _BLOGS_DIR,
            valid_only=True,
            subgroups=["valid-group/valid-subgroup"],
        )
        triples = result.flatten()
        blog_names = [b.blog_folder_name for _, _, b in triples]
        assert blog_names == ["01-intro-to-html", "02-css-layouts"]


class TestBlogModelProperties:
    """Blog 的 cached_property 测试."""

    def test_blog_folder_name(self):
        result = list_blogs(
            _BLOGS_DIR, valid_only=True, subgroups=["valid-group/valid-subgroup"]
        )
        blog = result.flatten()[0][2]
        assert blog.blog_folder_name == "01-intro-to-html"

    def test_subgroup_folder_name(self):
        result = list_blogs(
            _BLOGS_DIR, valid_only=True, subgroups=["valid-group/valid-subgroup"]
        )
        blog = result.flatten()[0][2]
        assert blog.subgroup_folder_name == "valid-subgroup"

    def test_group_folder_name(self):
        result = list_blogs(
            _BLOGS_DIR, valid_only=True, subgroups=["valid-group/valid-subgroup"]
        )
        blog = result.flatten()[0][2]
        assert blog.group_folder_name == "valid-group"

    def test_full_folder_name(self):
        result = list_blogs(
            _BLOGS_DIR, valid_only=True, subgroups=["valid-group/valid-subgroup"]
        )
        blog = result.flatten()[0][2]
        assert blog.full_folder_name == "valid-group/valid-subgroup/01-intro-to-html"


class TestListBlogsEdgeCases:
    def test_nonexistent_dir_returns_empty(self):
        result = list_blogs(Path("/tmp/nonexistent_scanner_v2_test"), valid_only=False)
        assert result.groups == []

    def test_subgroups_none_means_no_filter(self):
        r1 = list_blogs(_BLOGS_DIR, valid_only=False, subgroups=None)
        r2 = list_blogs(_BLOGS_DIR, valid_only=False)
        assert len(r1.flatten()) == len(r2.flatten())


# ============================================================================
# collect_doc_problems
# ============================================================================


class TestCollectDocProblems:
    def test_valid_doc_returns_empty(self):
        from cookiecutter_pywf_unlisted_blog_demo.scanner import collect_doc_problems

        result = list_groups(_BLOGS_DIR, valid_only=True)
        problems = collect_doc_problems(result.groups[0].doc)
        assert problems == []

    def test_missing_fields_reported(self):
        from cookiecutter_pywf_unlisted_blog_demo.scanner import collect_doc_problems

        result = list_groups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group_folder_name: g for g in result.groups}
        problems = collect_doc_problems(by_name["no-readme-group"].doc)
        assert any("MISSING" in p for p in problems)

    def test_invalid_fields_reported(self):
        from cookiecutter_pywf_unlisted_blog_demo.scanner import collect_doc_problems

        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["invalid-group"])
        sg = result.groups[0].subgroups[0]
        problems = collect_doc_problems(sg.doc)
        assert any("INVALID" in p for p in problems)


# ============================================================================
# print methods
# ============================================================================


class TestPrintMethods:
    def test_list_group_result_print(self, capsys):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        result.print()
        out = capsys.readouterr().out
        assert "valid-group" in out

    def test_list_subgroup_result_print(self, capsys):
        result = list_subgroups(_BLOGS_DIR, valid_only=True)
        result.print()
        out = capsys.readouterr().out
        assert "valid-subgroup" in out

    def test_list_blog_result_print(self, capsys):
        result = list_blogs(_BLOGS_DIR, valid_only=True)
        result.print()
        out = capsys.readouterr().out
        assert "01-intro-to-html" in out


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.scanner",
        preview=False,
    )

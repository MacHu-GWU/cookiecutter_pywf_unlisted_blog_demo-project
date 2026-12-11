# -*- coding: utf-8 -*-

"""
Unit tests for ``cookiecutter_pywf_unlisted_blog_demo.scanner``: the folder-name
validators, ``list_groups`` / ``list_subgroups`` / ``list_blogs``, and the
recursive field checks ``all_doc_field_valid`` / ``collect_doc_problems``.

Most tests read the shared fixture tree ``tests/data/blogs/``.
"""

from cookiecutter_pywf_unlisted_blog_demo.scanner import all_doc_field_valid
from cookiecutter_pywf_unlisted_blog_demo.scanner import collect_doc_problems
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_blog_dir
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_blog_folder_name
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_group_dir
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_group_folder_name
from cookiecutter_pywf_unlisted_blog_demo.scanner import is_valid_h1
from cookiecutter_pywf_unlisted_blog_demo.scanner import list_blogs
from cookiecutter_pywf_unlisted_blog_demo.scanner import list_groups
from cookiecutter_pywf_unlisted_blog_demo.scanner import list_subgroups

import pytest

from datetime import date
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.models import BlogDoc
from cookiecutter_pywf_unlisted_blog_demo.models import FieldStatusEnum
from cookiecutter_pywf_unlisted_blog_demo.models import SubGroupDoc
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup

_BLOGS_DIR = Path(__file__).parent / "data" / "blogs"

_NONEXISTENT_DIR = Path("/tmp/nonexistent_scanner_test_dir")

# The 4 visible, validly named groups, sorted.
_ALL_GROUP_NAMES = [
    "invalid-group",
    "no-readme-group",
    "partial-group",
    "valid-group",
]

_BLOG_FIELD_PATHS = [
    "metadata.blog_id",
    "metadata.description",
    "metadata.created_at",
    "metadata.updated_at",
    "metadata.author",
    "prop.h1",
    "prop.body",
]

_SUBGROUP_FIELD_PATHS = [
    "metadata.blog_id",
    "metadata.description",
    "metadata.created_at",
    "metadata.updated_at",
    "prop.h1",
    "prop.body",
    "prop.toc",
]


def _valid_blog_text(**overrides: str | None) -> str:
    """A Blog README.md in the front matter format; ``None`` drops a field."""
    fields = {
        "blog_id": "ABCDEFGHJKMNPQRS",
        "description": '"What this post covers"',
        "author": '"Alice"',
        "created_at": '"2026-05-01"',
        "updated_at": '"2026-05-16"',
    }
    fields.update(overrides)
    lines = [f"{k}: {v}" for k, v in fields.items() if v is not None]
    return "---\n" + "\n".join(lines) + "\n---\n\n# A Blog\n\nSome content.\n"


def _subgroups_by_name(result, group_name: str) -> dict:
    by_group = {g.group.group_folder_name: g for g in result.groups}
    return {sg.subgroup_folder_name: sg for sg in by_group[group_name].subgroups}


def _blogs_by_name(result) -> dict:
    return {b.blog_folder_name: b for _, _, b in result.flatten()}


# ============================================================================
# Validators
# ============================================================================


class TestValidators:
    @pytest.mark.parametrize(
        "name", ["by-role", "ai-engineer", "Topic1", "abc", "A-B-3"]
    )
    def test_valid_folder_names(self, name):
        assert is_valid_group_folder_name(name) is True

    @pytest.mark.parametrize(
        "name", [".hidden", "has spaces", "under_score", "a.b", "café", "a/b", ""]
    )
    def test_invalid_folder_names(self, name):
        assert is_valid_group_folder_name(name) is False

    def test_is_valid_group_dir(self):
        assert is_valid_group_dir(_BLOGS_DIR / "valid-group") is True
        assert is_valid_group_dir(_BLOGS_DIR / ".hidden-group") is False
        assert is_valid_group_dir(_BLOGS_DIR / "bad_underscore") is False
        # A file is not a group dir even if its name is valid.
        assert is_valid_group_dir(_BLOGS_DIR / "no-readme-group" / "chore.txt") is False

    @pytest.mark.parametrize("name", ["01-intro", "3-abc", "99-long-slug-name"])
    def test_valid_blog_folder_names(self, name):
        assert is_valid_blog_folder_name(name) is True

    @pytest.mark.parametrize(
        "name", ["abc-no-digit-start", "bad_underscore", ".hidden", "", "01 space"]
    )
    def test_invalid_blog_folder_names(self, name):
        assert is_valid_blog_folder_name(name) is False

    def test_is_valid_blog_dir(self):
        sg = _BLOGS_DIR / "valid-group" / "valid-subgroup"
        assert is_valid_blog_dir(sg / "01-intro-to-html") is True
        assert is_valid_blog_dir(sg / "bad_folder_name") is False
        assert is_valid_blog_dir(sg / "01-does-not-exist") is False

    @pytest.mark.parametrize(
        "h1", ["Normal Title", "AI - Future: 2025", "中文", "!@#", ""]
    )
    def test_is_valid_h1_always_true(self, h1):
        assert is_valid_h1(h1) is True


# ============================================================================
# all_doc_field_valid / collect_doc_problems
# ============================================================================


class TestAllDocFieldValid:
    def test_valid_blog(self):
        assert all_doc_field_valid(parse_blog(_valid_blog_text())) is True

    @pytest.mark.parametrize(
        "field",
        ["blog_id", "description", "author", "created_at", "updated_at"],
    )
    def test_each_missing_blog_metadata_field_fails(self, field):
        """Every front matter field is required: dropping any one fails the check."""
        doc = parse_blog(_valid_blog_text(**{field: None}))
        assert all_doc_field_valid(doc) is False
        assert collect_doc_problems(doc) == [f"metadata.{field}: MISSING"]

    def test_missing_url_is_not_a_problem(self):
        """``url`` is written by the build: MISSING does not fail the check."""
        doc = parse_blog(_valid_blog_text())
        assert doc.metadata.url.is_missing
        assert all_doc_field_valid(doc) is True
        assert collect_doc_problems(doc) == []

    def test_invalid_url_is_a_problem(self):
        doc = parse_blog(_valid_blog_text(url="123"))
        assert all_doc_field_valid(doc) is False
        assert collect_doc_problems(doc) == [
            "metadata.url: INVALID — url is not a string: 123"
        ]

    def test_empty_doc_fails(self):
        assert all_doc_field_valid(BlogDoc()) is False
        assert all_doc_field_valid(SubGroupDoc()) is False


class TestCollectDocProblems:
    def test_valid_doc_returns_empty(self):
        result = list_groups(_BLOGS_DIR, valid_only=True)
        assert collect_doc_problems(result.groups[0].doc) == []

    def test_empty_blog_doc_lists_every_field(self):
        """The recursion walks into metadata and prop and prefixes each path."""
        problems = collect_doc_problems(BlogDoc())
        assert problems == [f"{p}: MISSING" for p in _BLOG_FIELD_PATHS]

    def test_empty_subgroup_doc_lists_every_field(self):
        problems = collect_doc_problems(SubGroupDoc())
        assert problems == [f"{p}: MISSING" for p in _SUBGROUP_FIELD_PATHS]

    def test_invalid_fields_report_the_error(self):
        doc = parse_blog(_valid_blog_text(blog_id="bad", updated_at='"2026-13-40"'))
        problems = collect_doc_problems(doc)
        assert len(problems) == 2
        assert problems[0].startswith("metadata.blog_id: INVALID — ")
        assert "'bad'" in problems[0]
        assert problems[1].startswith("metadata.updated_at: INVALID — ")

    def test_invalid_without_error_text(self):
        """An INVALID field with no error message still yields a readable line."""
        doc = BlogDoc()
        doc.metadata.blog_id.status = FieldStatusEnum.INVALID
        problems = collect_doc_problems(doc)
        assert problems[0] == "metadata.blog_id: INVALID — unknown error"

    def test_fixture_partial_subgroup(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["valid-group"])
        doc = _subgroups_by_name(result, "valid-group")["partial-subgroup"].doc
        assert collect_doc_problems(doc) == [
            "metadata.created_at: MISSING",
            "metadata.updated_at: MISSING",
            "prop.body: MISSING",
            "prop.toc: MISSING",
        ]

    def test_fixture_invalid_subgroup(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["invalid-group"])
        problems = collect_doc_problems(result.groups[0].subgroups[0].doc)
        paths = [p.split(":")[0] for p in problems if "INVALID" in p]
        assert paths == [
            "metadata.blog_id",
            "metadata.created_at",
            "metadata.updated_at",
        ]

    def test_fixture_no_readme_group(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        by_name = {g.group_folder_name: g for g in result.groups}
        problems = collect_doc_problems(by_name["no-readme-group"].doc)
        assert problems == ["prop.h1: MISSING", "prop.body: MISSING"]


# ============================================================================
# list_groups
# ============================================================================


class TestListGroupsValidOnlyFalse:
    """valid_only=False: every validly named folder is returned."""

    def _by_name(self) -> dict:
        result = list_groups(_BLOGS_DIR, valid_only=False)
        return {g.group_folder_name: g for g in result.groups}

    def test_returns_all_visible_groups(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        names = [g.group_folder_name for g in result.groups]
        assert names == _ALL_GROUP_NAMES
        assert ".hidden-group" not in names

    def test_no_readme_group_has_missing_doc(self):
        doc = self._by_name()["no-readme-group"].doc
        assert doc.prop.h1.status == FieldStatusEnum.MISSING
        assert doc.prop.body.status == FieldStatusEnum.MISSING

    def test_invalid_group_has_missing_h1(self):
        doc = self._by_name()["invalid-group"].doc
        assert doc.prop.h1.status == FieldStatusEnum.MISSING
        assert doc.prop.body.status == FieldStatusEnum.VALID

    def test_partial_group_body_missing(self):
        doc = self._by_name()["partial-group"].doc
        assert doc.prop.h1.status == FieldStatusEnum.VALID
        assert doc.prop.h1.value == "Data Science"
        assert doc.prop.body.status == FieldStatusEnum.MISSING

    def test_valid_group_all_valid(self):
        doc = self._by_name()["valid-group"].doc
        assert doc.prop.h1.value == "Software Engineering"
        assert doc.prop.body.status == FieldStatusEnum.VALID


class TestListGroupsValidOnlyTrue:
    """valid_only=True (the default): only groups whose fields are all VALID."""

    def test_only_valid_group_returned(self):
        result = list_groups(_BLOGS_DIR)
        assert [g.group_folder_name for g in result.groups] == ["valid-group"]
        assert result.groups[0].doc.prop.h1.value == "Software Engineering"


class TestListGroupsEdgeCases:
    def test_nonexistent_dir_returns_empty(self):
        assert list_groups(_NONEXISTENT_DIR, valid_only=False).groups == []

    def test_path_is_absolute_string(self):
        result = list_groups(_BLOGS_DIR, valid_only=False)
        for g in result.groups:
            assert Path(g.path).is_absolute()


# ============================================================================
# list_subgroups
# ============================================================================


class TestListSubGroupsValidOnlyFalse:
    """valid_only=False: every validly named folder is returned."""

    def _sg(self, group: str, subgroup: str):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        return _subgroups_by_name(result, group)[subgroup]

    def test_returns_all_groups(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        names = [g.group.group_folder_name for g in result.groups]
        assert names == _ALL_GROUP_NAMES

    def test_valid_group_has_all_subgroups(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        assert list(_subgroups_by_name(result, "valid-group")) == [
            "invalid-subgroup",
            "no-readme-subgroup",
            "partial-subgroup",
            "valid-subgroup",
        ]

    @pytest.mark.parametrize("subgroup", ["no-readme-subgroup", "invalid-subgroup"])
    def test_unparsable_subgroup_has_missing_fields(self, subgroup):
        doc = self._sg("valid-group", subgroup).doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.MISSING
        assert doc.metadata.description.status == FieldStatusEnum.MISSING
        assert doc.prop.h1.status == FieldStatusEnum.MISSING
        assert doc.prop.toc.status == FieldStatusEnum.MISSING

    def test_partial_subgroup_has_some_valid_some_missing(self):
        doc = self._sg("valid-group", "partial-subgroup").doc
        assert doc.metadata.blog_id.value == "XyZw9876Lmnp5432"
        assert (
            doc.metadata.description.value == "Backend architecture and design patterns"
        )
        assert doc.prop.h1.value == "Backend Systems"
        assert doc.metadata.created_at.status == FieldStatusEnum.MISSING
        assert doc.metadata.updated_at.status == FieldStatusEnum.MISSING
        assert doc.prop.body.status == FieldStatusEnum.MISSING
        assert doc.prop.toc.status == FieldStatusEnum.MISSING

    def test_valid_subgroup_all_valid(self):
        doc = self._sg("valid-group", "valid-subgroup").doc
        assert all_doc_field_valid(doc) is True
        assert doc.metadata.blog_id.value == "AbCdEfGh23456789"
        assert (
            doc.metadata.description.value
            == "Learn the basics of modern web development"
        )
        assert doc.metadata.created_at.value == date(2025, 3, 15)
        assert doc.metadata.updated_at.value == date(2025, 3, 15)
        assert doc.prop.h1.value == "Web Development Fundamentals"
        assert [link.title for link in doc.prop.toc.value] == [
            "Introduction to HTML",
            "CSS Layouts",
        ]

    def test_subgroup_under_invalid_group_has_invalid_fields(self):
        doc = self._sg("invalid-group", "some-subgroup").doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.INVALID
        assert doc.metadata.description.status == FieldStatusEnum.VALID
        assert doc.metadata.created_at.status == FieldStatusEnum.INVALID
        assert doc.metadata.updated_at.status == FieldStatusEnum.INVALID

    def test_empty_subgroup_no_readme(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False)
        sg_by_name = _subgroups_by_name(result, "partial-group")
        assert list(sg_by_name) == ["empty-subgroup"]
        doc = sg_by_name["empty-subgroup"].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.MISSING


class TestListSubGroupsValidOnlyTrue:
    """valid_only=True (the default): only subgroups whose fields are all VALID."""

    def test_only_valid_subgroups_returned(self):
        result = list_subgroups(_BLOGS_DIR)
        names = sorted(sg.full_folder_name for _, sg in result.flatten())
        assert names == [
            "no-readme-group/another-valid-subgroup",
            "valid-group/valid-subgroup",
        ]

    def test_groups_with_no_valid_subgroups_still_appear(self):
        """valid_only filters subgroups; the groups themselves always appear."""
        result = list_subgroups(_BLOGS_DIR)
        names = [g.group.group_folder_name for g in result.groups]
        assert names == _ALL_GROUP_NAMES


class TestListSubGroupsGroupFilter:
    def test_filter_single_group(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["valid-group"])
        assert [g.group.group_folder_name for g in result.groups] == ["valid-group"]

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
        sg_names = [sg.subgroup_folder_name for sg in result.groups[0].subgroups]
        assert sg_names == ["valid-subgroup"]

    def test_none_means_no_filter(self):
        r1 = list_subgroups(_BLOGS_DIR, valid_only=False, groups=None)
        r2 = list_subgroups(_BLOGS_DIR, valid_only=False)
        assert len(r1.groups) == len(r2.groups) == len(_ALL_GROUP_NAMES)


class TestSubGroupModelProperties:
    def test_folder_names(self):
        result = list_subgroups(_BLOGS_DIR, valid_only=False, groups=["valid-group"])
        sg = result.groups[0].subgroups[0]
        assert sg.subgroup_folder_name == "invalid-subgroup"
        assert sg.group_folder_name == "valid-group"
        assert sg.full_folder_name == "valid-group/invalid-subgroup"


class TestListSubGroupsEdgeCases:
    def test_nonexistent_dir_returns_empty(self):
        assert list_subgroups(_NONEXISTENT_DIR, valid_only=False).groups == []


# ============================================================================
# list_blogs
# ============================================================================


class TestListBlogsValidOnlyFalse:
    """valid_only=False: every validly named folder is returned."""

    def test_returns_all_groups(self):
        result = list_blogs(_BLOGS_DIR, valid_only=False)
        names = [g.group.group_folder_name for g in result.groups]
        assert names == _ALL_GROUP_NAMES

    def test_valid_subgroup_has_all_blogs(self):
        result = list_blogs(
            _BLOGS_DIR, valid_only=False, subgroups=["valid-group/valid-subgroup"]
        )
        blog_names = [b.blog_folder_name for _, _, b in result.flatten()]
        # bad_folder_name is excluded (underscore); 4 valid folder names remain.
        assert blog_names == [
            "01-intro-to-html",
            "02-css-layouts",
            "03-no-readme",
            "04-invalid-blog",
        ]

    @pytest.mark.parametrize("blog", ["03-no-readme", "04-invalid-blog"])
    def test_unparsable_blog_has_missing_fields(self, blog):
        doc = _blogs_by_name(list_blogs(_BLOGS_DIR, valid_only=False))[blog].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.MISSING
        assert doc.metadata.author.status == FieldStatusEnum.MISSING
        assert doc.prop.h1.status == FieldStatusEnum.MISSING

    def test_valid_blog_all_valid(self):
        doc = _blogs_by_name(list_blogs(_BLOGS_DIR, valid_only=False))[
            "01-intro-to-html"
        ].doc
        assert all_doc_field_valid(doc) is True
        assert doc.metadata.blog_id.value == "Tb4kRm7xNcWq2pYh"
        assert doc.metadata.description.value == "Learn the basics of HTML markup"
        assert doc.metadata.author.value == "Alice"
        assert doc.metadata.created_at.value == date(2025, 3, 10)
        assert doc.metadata.updated_at.value == date(2025, 3, 10)
        assert doc.prop.h1.value == "Introduction to HTML"

    def test_blog_under_invalid_group_has_invalid_fields(self):
        doc = _blogs_by_name(list_blogs(_BLOGS_DIR, valid_only=False))[
            "01-some-blog"
        ].doc
        assert doc.metadata.blog_id.status == FieldStatusEnum.INVALID
        assert doc.metadata.author.value == "Eve"
        assert doc.metadata.created_at.status == FieldStatusEnum.INVALID
        assert doc.metadata.updated_at.status == FieldStatusEnum.INVALID
        assert doc.prop.body.status == FieldStatusEnum.MISSING


class TestListBlogsValidOnlyTrue:
    """valid_only=True (the default): only blogs whose fields are all VALID."""

    def test_only_valid_blogs_returned(self):
        result = list_blogs(_BLOGS_DIR)
        blog_names = sorted(b.blog_folder_name for _, _, b in result.flatten())
        assert blog_names == ["01-etl-basics", "01-intro-to-html", "02-css-layouts"]

    def test_groups_and_subgroups_still_appear(self):
        """valid_only filters blogs only; groups and subgroups always appear."""
        result = list_blogs(_BLOGS_DIR)
        group_names = [g.group.group_folder_name for g in result.groups]
        assert group_names == _ALL_GROUP_NAMES

    def test_blog_missing_one_field_excluded(self, tmp_path):
        """A blog missing only its description is filtered out."""
        sg = tmp_path / "g" / "sg"
        (sg / "01-ok").mkdir(parents=True)
        (sg / "02-no-desc").mkdir(parents=True)
        (sg / "01-ok" / "README.md").write_text(_valid_blog_text(), encoding="utf-8")
        (sg / "02-no-desc" / "README.md").write_text(
            _valid_blog_text(description=None), encoding="utf-8"
        )
        result = list_blogs(tmp_path)
        assert [b.blog_folder_name for _, _, b in result.flatten()] == ["01-ok"]


class TestListBlogsSubGroupFilter:
    def test_filter_single_subgroup(self):
        result = list_blogs(
            _BLOGS_DIR,
            valid_only=False,
            subgroups=["valid-group/valid-subgroup"],
        )
        assert [g.group.group_folder_name for g in result.groups] == ["valid-group"]
        sg_names = [
            sg.subgroup.subgroup_folder_name for sg in result.groups[0].subgroups
        ]
        assert sg_names == ["valid-subgroup"]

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

    @pytest.mark.parametrize("name", ["does-not/exist", "valid-group"])
    def test_filter_matches_nothing(self, name):
        """Unknown names and bare group names (no ``/``) select nothing."""
        result = list_blogs(_BLOGS_DIR, valid_only=False, subgroups=[name])
        assert result.groups == []

    def test_filter_combined_with_valid_only(self):
        result = list_blogs(
            _BLOGS_DIR,
            valid_only=True,
            subgroups=["valid-group/valid-subgroup"],
        )
        blog_names = [b.blog_folder_name for _, _, b in result.flatten()]
        assert blog_names == ["01-intro-to-html", "02-css-layouts"]

    def test_none_means_no_filter(self):
        r1 = list_blogs(_BLOGS_DIR, valid_only=False, subgroups=None)
        r2 = list_blogs(_BLOGS_DIR, valid_only=False)
        assert len(r1.flatten()) == len(r2.flatten())


class TestBlogModelProperties:
    def test_folder_names(self):
        result = list_blogs(_BLOGS_DIR, subgroups=["valid-group/valid-subgroup"])
        blog = result.flatten()[0][2]
        assert blog.blog_folder_name == "01-intro-to-html"
        assert blog.subgroup_folder_name == "valid-subgroup"
        assert blog.group_folder_name == "valid-group"
        assert blog.full_folder_name == "valid-group/valid-subgroup/01-intro-to-html"


class TestListBlogsEdgeCases:
    def test_nonexistent_dir_returns_empty(self):
        assert list_blogs(_NONEXISTENT_DIR, valid_only=False).groups == []


# ============================================================================
# flatten helpers
# ============================================================================


class TestFlatten:
    def test_list_subgroup_result_flatten(self):
        pairs = list_subgroups(_BLOGS_DIR, valid_only=False).flatten()
        assert all(len(pair) == 2 for pair in pairs)
        full_names = [sg.full_folder_name for _, sg in pairs]
        assert "valid-group/valid-subgroup" in full_names

    def test_list_blog_result_flatten(self):
        triples = list_blogs(_BLOGS_DIR, valid_only=False).flatten()
        assert all(len(t) == 3 for t in triples)
        blog_names = [b.blog_folder_name for _, _, b in triples]
        assert "01-intro-to-html" in blog_names
        assert "02-css-layouts" in blog_names


# ============================================================================
# print methods
# ============================================================================


class TestPrintMethods:
    def test_list_group_result_print(self, capsys):
        list_groups(_BLOGS_DIR, valid_only=False).print()
        assert "valid-group" in capsys.readouterr().out

    def test_list_subgroup_result_print(self, capsys):
        list_subgroups(_BLOGS_DIR).print()
        out = capsys.readouterr().out
        assert "valid-group/valid-subgroup | Web Development Fundamentals" in out

    def test_list_blog_result_print(self, capsys):
        list_blogs(_BLOGS_DIR).print()
        out = capsys.readouterr().out
        assert (
            "valid-group/valid-subgroup/01-intro-to-html | Introduction to HTML" in out
        )


def test_parse_subgroup_fixture_matches_scanner():
    """The scanner returns exactly what the parser gives for the same file."""
    path = _BLOGS_DIR / "valid-group" / "valid-subgroup" / "README.md"
    expected = parse_subgroup(path.read_text(encoding="utf-8"))
    result = list_subgroups(_BLOGS_DIR, groups=["valid-group"])
    assert result.groups[0].subgroups[0].doc == expected


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.scanner",
        preview=False,
    )

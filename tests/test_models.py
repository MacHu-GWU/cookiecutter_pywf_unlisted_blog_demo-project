# -*- coding: utf-8 -*-

"""
Tests for the pydantic models in ``cookiecutter_pywf_unlisted_blog_demo.models``.

Test groups:

- TestDocField / TestFieldStatusEnum: the three-state field and its helpers.
- TestBaseMetadata / TestSubGroupMetadata / TestBlogMetadata: front matter
  fields, all MISSING by default, accepting VALID / INVALID DocFields.
- TestBaseProperty and subclasses: the H1, the body and the subgroup TOC.
- TestDocs: the Doc containers.
"""

from cookiecutter_pywf_unlisted_blog_demo.models import BaseMetadata
from cookiecutter_pywf_unlisted_blog_demo.models import BaseProperty
from cookiecutter_pywf_unlisted_blog_demo.models import BlogDoc
from cookiecutter_pywf_unlisted_blog_demo.models import BlogMetadata
from cookiecutter_pywf_unlisted_blog_demo.models import BlogProperty
from cookiecutter_pywf_unlisted_blog_demo.models import DocField
from cookiecutter_pywf_unlisted_blog_demo.models import FieldStatusEnum
from cookiecutter_pywf_unlisted_blog_demo.models import GroupDoc
from cookiecutter_pywf_unlisted_blog_demo.models import GroupProperty
from cookiecutter_pywf_unlisted_blog_demo.models import Link
from cookiecutter_pywf_unlisted_blog_demo.models import SubGroupDoc
from cookiecutter_pywf_unlisted_blog_demo.models import SubGroupMetadata
from cookiecutter_pywf_unlisted_blog_demo.models import SubGroupProperty

from datetime import date

from cookiecutter_pywf_unlisted_blog_demo.utils import new_blog_id


# ============================================================================
# DocField
# ============================================================================


class TestDocField:
    def test_default_is_missing(self):
        f = DocField()
        assert f.status == FieldStatusEnum.MISSING
        assert f.raw is None
        assert f.value is None
        assert f.error is None

    def test_valid_field(self):
        f = DocField(status=FieldStatusEnum.VALID, raw="hello", value="hello")
        assert f.is_valid
        assert not f.is_missing
        assert not f.is_invalid
        assert f.value == "hello"

    def test_invalid_field(self):
        f = DocField(
            status=FieldStatusEnum.INVALID,
            raw="bad",
            error="not valid",
        )
        assert f.is_invalid
        assert not f.is_valid
        assert f.raw == "bad"
        assert f.error == "not valid"
        assert f.value is None

    def test_missing_field(self):
        f = DocField()
        assert f.is_missing
        assert not f.is_valid
        assert not f.is_invalid

    def test_typed_value_str(self):
        f = DocField[str](status=FieldStatusEnum.VALID, value="abc")
        assert f.value == "abc"

    def test_typed_value_date(self):
        d = date(2026, 5, 15)
        f = DocField[date](status=FieldStatusEnum.VALID, value=d)
        assert f.value == d


class TestFieldStatusEnum:
    def test_values(self):
        assert FieldStatusEnum.MISSING.value == "missing"
        assert FieldStatusEnum.INVALID.value == "invalid"
        assert FieldStatusEnum.VALID.value == "valid"

    def test_is_str_enum(self):
        assert isinstance(FieldStatusEnum.VALID, str)


# ============================================================================
# Metadata: every field defaults to MISSING and accepts any DocField
# ============================================================================


def _valid_blog_id_field(bid: str | None = None) -> DocField[str]:
    bid = bid or new_blog_id()
    return DocField(status=FieldStatusEnum.VALID, raw=bid, value=bid)


def _valid_str_field(val: str) -> DocField[str]:
    return DocField(status=FieldStatusEnum.VALID, raw=val, value=val)


def _valid_date_field(d: date) -> DocField[date]:
    return DocField(status=FieldStatusEnum.VALID, raw=d.isoformat(), value=d)


def _invalid_field(raw: str, error: str) -> DocField:
    return DocField(status=FieldStatusEnum.INVALID, raw=raw, error=error)


BASE_METADATA_FIELDS = [
    "blog_id",
    "description",
    "created_at",
    "updated_at",
]
REMOVED_FIELDS = [
    "topic",
    "update_at",
    "link",
]


class TestBaseMetadata:
    def test_field_names(self):
        assert list(BaseMetadata.model_fields) == BASE_METADATA_FIELDS

    def test_all_defaults_are_missing(self):
        m = BaseMetadata()
        for name in BASE_METADATA_FIELDS:
            assert getattr(m, name).is_missing, name

    def test_all_valid(self):
        bid = new_blog_id()
        m = BaseMetadata(
            blog_id=_valid_blog_id_field(bid),
            description=_valid_str_field("测试描述"),
            created_at=_valid_date_field(date(2026, 5, 1)),
            updated_at=_valid_date_field(date(2026, 5, 15)),
        )
        assert m.blog_id.value == bid
        assert m.description.value == "测试描述"
        assert m.created_at.value == date(2026, 5, 1)
        assert m.updated_at.value == date(2026, 5, 15)

    def test_invalid_blog_id(self):
        m = BaseMetadata(blog_id=_invalid_field("bad", "too short"))
        assert m.blog_id.is_invalid
        assert m.blog_id.raw == "bad"
        assert m.blog_id.error == "too short"
        assert m.description.is_missing

    def test_removed_fields_absent(self):
        m = BaseMetadata()
        for name in REMOVED_FIELDS + ["author"]:
            assert not hasattr(m, name), name

    def test_defaults_are_not_shared(self):
        """Pydantic copies mutable defaults, so instances never share a DocField."""
        a = BaseMetadata()
        b = BaseMetadata()
        a.blog_id.status = FieldStatusEnum.VALID
        assert b.blog_id.is_missing


class TestSubGroupMetadata:
    def test_is_base_metadata(self):
        assert issubclass(SubGroupMetadata, BaseMetadata)
        assert list(SubGroupMetadata.model_fields) == BASE_METADATA_FIELDS

    def test_default_missing(self):
        m = SubGroupMetadata()
        for name in BASE_METADATA_FIELDS:
            assert getattr(m, name).is_missing, name
        assert not hasattr(m, "author")

    def test_valid(self):
        m = SubGroupMetadata(
            blog_id=_valid_blog_id_field(),
            description=_valid_str_field("SubGroup 描述"),
        )
        assert m.blog_id.is_valid
        assert m.description.value == "SubGroup 描述"
        assert m.updated_at.is_missing


class TestBlogMetadata:
    def test_field_names(self):
        assert issubclass(BlogMetadata, BaseMetadata)
        assert list(BlogMetadata.model_fields) == BASE_METADATA_FIELDS + [
            "author",
            "draft",
        ]

    def test_default_missing_including_author(self):
        m = BlogMetadata()
        for name in BASE_METADATA_FIELDS + ["author"]:
            assert getattr(m, name).is_missing, name

    def test_draft_defaults_to_valid_false(self):
        m = BlogMetadata()
        assert m.draft.is_valid
        assert m.draft.value is False
        assert m.is_draft is False
        m = BlogMetadata(draft=DocField(status=FieldStatusEnum.VALID, value=True))
        assert m.is_draft is True

    def test_all_valid_with_author(self):
        m = BlogMetadata(
            blog_id=_valid_blog_id_field(),
            description=_valid_str_field("Blog 描述"),
            author=_valid_str_field("UbdemoAuthor"),
            created_at=_valid_date_field(date(2026, 5, 1)),
            updated_at=_valid_date_field(date(2026, 5, 15)),
        )
        assert m.author.value == "UbdemoAuthor"
        assert m.description.value == "Blog 描述"

    def test_author_missing_others_valid(self):
        m = BlogMetadata(
            blog_id=_valid_blog_id_field(),
            description=_valid_str_field("Blog 描述"),
        )
        assert m.description.is_valid
        assert m.author.is_missing

    def test_invalid_author(self):
        m = BlogMetadata(author=_invalid_field("123", "author is not a string"))
        assert m.author.is_invalid
        assert m.author.error == "author is not a string"


# ============================================================================
# Property: the H1 and the body (plus the TOC for subgroups)
# ============================================================================


class TestBaseProperty:
    def test_field_names(self):
        assert list(BaseProperty.model_fields) == ["h1", "body"]

    def test_all_defaults_are_missing(self):
        p = BaseProperty()
        assert p.h1.is_missing
        assert p.body.is_missing

    def test_all_valid(self):
        p = BaseProperty(
            h1=_valid_str_field("标题"),
            body=_valid_str_field("\n正文\n"),
        )
        assert p.h1.value == "标题"
        assert p.body.value == "\n正文\n"

    def test_invalid_body_keeps_value(self):
        p = BaseProperty(
            body=DocField(
                status=FieldStatusEnum.INVALID,
                raw="x",
                value="x",
                error="hand-written AI reader link",
            ),
        )
        assert p.body.is_invalid
        assert p.body.value == "x"

    def test_removed_fields_absent(self):
        p = BaseProperty()
        for name in REMOVED_FIELDS + ["author", "toc"]:
            assert not hasattr(p, name), name


class TestGroupProperty:
    def test_defaults_missing(self):
        p = GroupProperty()
        assert p.h1.is_missing
        assert p.body.is_missing

    def test_valid(self):
        p = GroupProperty(
            h1=_valid_str_field("Group 标题"),
            body=_valid_str_field("介绍文字"),
        )
        assert p.h1.value == "Group 标题"
        assert p.body.value == "介绍文字"

    def test_no_extra_fields(self):
        assert list(GroupProperty.model_fields) == ["h1", "body"]


class TestSubGroupProperty:
    def test_field_names(self):
        assert list(SubGroupProperty.model_fields) == ["h1", "body", "toc"]

    def test_defaults_missing(self):
        p = SubGroupProperty()
        assert p.h1.is_missing
        assert p.body.is_missing
        assert p.toc.is_missing

    def test_valid_toc(self):
        links = [
            Link(title="文章一", url="https://example.com/a"),
            Link(title="文章二", url="https://example.com/b"),
        ]
        p = SubGroupProperty(
            h1=_valid_str_field("SubGroup 标题"),
            toc=DocField(status=FieldStatusEnum.VALID, value=links),
        )
        assert p.h1.value == "SubGroup 标题"
        assert p.toc.value == links
        assert p.toc.value[1].url == "https://example.com/b"

    def test_toc_from_dicts(self):
        """Pydantic validates the generic value into Link objects."""
        p = SubGroupProperty(
            toc={
                "status": "valid",
                "value": [{"title": "a", "url": "https://example.com/a"}],
            },
        )
        assert p.toc.is_valid
        assert p.toc.value == [Link(title="a", url="https://example.com/a")]


class TestBlogProperty:
    def test_defaults_missing(self):
        p = BlogProperty()
        assert p.h1.is_missing
        assert p.body.is_missing

    def test_no_author_or_toc(self):
        """author moved to BlogMetadata; only subgroups have a TOC."""
        assert list(BlogProperty.model_fields) == ["h1", "body"]


# ============================================================================
# Doc
# ============================================================================


class TestDocs:
    def test_group_doc(self):
        doc = GroupDoc()
        assert isinstance(doc.prop, GroupProperty)
        assert not hasattr(doc, "metadata")

    def test_subgroup_doc(self):
        doc = SubGroupDoc()
        assert isinstance(doc.metadata, SubGroupMetadata)
        assert isinstance(doc.prop, SubGroupProperty)
        assert doc.metadata.blog_id.is_missing
        assert doc.prop.toc.is_missing

    def test_blog_doc(self):
        doc = BlogDoc(
            metadata=BlogMetadata(author=_valid_str_field("UbdemoAuthor")),
            prop=BlogProperty(h1=_valid_str_field("T")),
        )
        assert doc.metadata.author.value == "UbdemoAuthor"
        assert doc.prop.h1.value == "T"
        assert doc.prop.body.is_missing


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.models",
        preview=False,
    )

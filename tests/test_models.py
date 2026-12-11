# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.models`` 的 Pydantic 数据模型.

测试组织:
- TestDocField: DocField 三态、便捷属性.
- TestFieldStatusEnum: 枚举值.
- TestMetadata: 各层级 Metadata, 字段默认 MISSING, 可赋 VALID/INVALID DocField.
- TestProperty: 各层级 Property, 同上.
"""

from datetime import date

from cookiecutter_pywf_unlisted_blog_demo.models import BaseMetadata
from cookiecutter_pywf_unlisted_blog_demo.models import BaseProperty
from cookiecutter_pywf_unlisted_blog_demo.models import BlogMetadata
from cookiecutter_pywf_unlisted_blog_demo.models import BlogProperty
from cookiecutter_pywf_unlisted_blog_demo.models import DocField
from cookiecutter_pywf_unlisted_blog_demo.models import FieldStatusEnum
from cookiecutter_pywf_unlisted_blog_demo.models import GroupProperty
from cookiecutter_pywf_unlisted_blog_demo.models import Link
from cookiecutter_pywf_unlisted_blog_demo.models import SubGroupMetadata
from cookiecutter_pywf_unlisted_blog_demo.models import SubGroupProperty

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
# Metadata — 各层级默认 MISSING, 可赋 DocField
# ============================================================================


def _valid_blog_id_field(bid: str | None = None) -> DocField[str]:
    bid = bid or new_blog_id()
    return DocField(status=FieldStatusEnum.VALID, raw=bid, value=bid)


def _invalid_blog_id_field(raw: str, error: str) -> DocField[str]:
    return DocField(status=FieldStatusEnum.INVALID, raw=raw, error=error)


class TestBaseMetadata:
    def test_default_blog_id_is_missing(self):
        m = BaseMetadata()
        assert m.blog_id.is_missing

    def test_valid_blog_id(self):
        bid = new_blog_id()
        m = BaseMetadata(blog_id=_valid_blog_id_field(bid))
        assert m.blog_id.is_valid
        assert m.blog_id.value == bid

    def test_invalid_blog_id(self):
        m = BaseMetadata(
            blog_id=_invalid_blog_id_field("bad", "too short"),
        )
        assert m.blog_id.is_invalid
        assert m.blog_id.raw == "bad"
        assert m.blog_id.error == "too short"


class TestSubGroupMetadata:
    def test_default_missing(self):
        m = SubGroupMetadata()
        assert m.blog_id.is_missing

    def test_valid(self):
        m = SubGroupMetadata(blog_id=_valid_blog_id_field())
        assert m.blog_id.is_valid


class TestBlogMetadata:
    def test_default_missing(self):
        m = BlogMetadata()
        assert m.blog_id.is_missing

    def test_valid(self):
        m = BlogMetadata(blog_id=_valid_blog_id_field())
        assert m.blog_id.is_valid


# ============================================================================
# Property — 各层级默认 MISSING, 可赋 DocField
# ============================================================================


def _valid_str_field(val: str) -> DocField[str]:
    return DocField(status=FieldStatusEnum.VALID, raw=val, value=val)


def _valid_date_field(d: date) -> DocField[date]:
    return DocField(status=FieldStatusEnum.VALID, raw=d.isoformat(), value=d)


def _valid_link_field(url: str) -> DocField[Link]:
    link = Link(title=url, url=url)
    return DocField(status=FieldStatusEnum.VALID, raw=f"[{url}]({url})", value=link)


class TestBaseProperty:
    def test_all_defaults_are_missing(self):
        p = BaseProperty()
        assert p.topic.is_missing
        assert p.update_at.is_missing
        assert p.link.is_missing

    def test_all_valid(self):
        p = BaseProperty(
            topic=_valid_str_field("测试主题"),
            update_at=_valid_date_field(date(2026, 5, 15)),
            link=_valid_link_field("https://example.com"),
        )
        assert p.topic.value == "测试主题"
        assert p.update_at.value == date(2026, 5, 15)
        assert p.link.value.url == "https://example.com"

    def test_partial_valid_partial_missing(self):
        p = BaseProperty(
            topic=_valid_str_field("主题"),
        )
        assert p.topic.is_valid
        assert p.update_at.is_missing
        assert p.link.is_missing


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

    def test_no_topic_or_link(self):
        p = GroupProperty()
        assert not hasattr(p, "topic")
        assert not hasattr(p, "link")


class TestSubGroupProperty:
    def test_defaults_missing(self):
        p = SubGroupProperty()
        assert p.topic.is_missing

    def test_valid(self):
        p = SubGroupProperty(topic=_valid_str_field("SubGroup 主题"))
        assert p.topic.value == "SubGroup 主题"


class TestBlogProperty:
    def test_defaults_missing_including_author(self):
        p = BlogProperty()
        assert p.topic.is_missing
        assert p.author.is_missing

    def test_all_valid_with_author(self):
        p = BlogProperty(
            topic=_valid_str_field("Blog 主题"),
            update_at=_valid_date_field(date(2026, 5, 15)),
            link=_valid_link_field("https://example.com"),
            author=_valid_str_field("UbdemoAuthor"),
        )
        assert p.author.value == "UbdemoAuthor"
        assert p.topic.value == "Blog 主题"

    def test_author_missing_others_valid(self):
        p = BlogProperty(
            topic=_valid_str_field("Blog 主题"),
            update_at=_valid_date_field(date(2026, 5, 15)),
            link=_valid_link_field("https://example.com"),
        )
        assert p.topic.is_valid
        assert p.author.is_missing


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.models",
        preview=False,
    )

# -*- coding: utf-8 -*-

"""
Tests for ``parse_group`` / ``parse_subgroup`` / ``parse_blog`` in
``cookiecutter_pywf_unlisted_blog_demo.m23_parser``.

Most inputs are files under ``tests/data/parser/*.md``, so a human can open
them in an editor and see the exact layout.

Test groups:

- TestParseBlogHappyPath: a complete, valid blog.
- TestParseBlogFieldMissing: one field MISSING at a time.
- TestParseBlogFieldInvalid: one field INVALID at a time.
- TestFrontmatter: YAML errors, non-mapping blocks, unquoted dates, edge cases.
- TestBody: byte-exact body, empty body, hand-written AI reader link.
- TestParseSubGroup: subgroup metadata and the TOC split.
- TestParseGroup: group title and body, front matter ignored.
- TestParseRealFiles: the sample files under ``blogs/``.
"""

from cookiecutter_pywf_unlisted_blog_demo.m23_parser import frontmatter_error
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_group
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_subgroup

import pytest
from datetime import date
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_BASE_URL
from cookiecutter_pywf_unlisted_blog_demo.m11_models import FieldStatusEnum
from cookiecutter_pywf_unlisted_blog_demo.m11_models import Link


_DATA_DIR = Path(__file__).parent / "data" / "parser"

_SAMPLE_SUBGROUP_DIR = (
    Path(__file__).parent.parent / "blogs" / "sample-group" / "sample-subgroup"
)

VALID_BLOG_ID = "E3Wq8VmFdVcSgCCU"

SUBGROUP_BLOG_ID = "d7j97HkT3bbkSv77"

BLOG_METADATA_FIELDS = [
    "blog_id",
    "description",
    "author",
    "created_at",
    "updated_at",
]

SUBGROUP_METADATA_FIELDS = [
    "blog_id",
    "description",
    "created_at",
    "updated_at",
]


def _read(name: str) -> str:
    return (_DATA_DIR / name).read_text(encoding="utf-8")


# ============================================================================
# parse_blog: happy path
# ============================================================================


class TestParseBlogHappyPath:
    def test_full_blog_all_fields_valid(self):
        doc = parse_blog(_read("blog_full.md"))
        md = doc.metadata
        assert md.blog_id.is_valid
        assert md.blog_id.value == VALID_BLOG_ID
        assert md.blog_id.raw == VALID_BLOG_ID
        assert md.description.is_valid
        assert md.description.value == "测试描述"
        assert md.author.is_valid
        assert md.author.value == "UbdemoAuthor"
        assert md.created_at.is_valid
        assert md.created_at.value == date(2026, 5, 1)
        assert md.created_at.raw == "2026-05-01"
        assert md.updated_at.is_valid
        assert md.updated_at.value == date(2026, 5, 14)
        assert doc.prop.h1.is_valid
        assert doc.prop.h1.value == "测试标题"
        assert doc.prop.body.is_valid
        assert doc.prop.body.value == "\n## 1. 正文\n\n一段正文.\n"

    def test_removed_fields_are_gone(self):
        """The old blockquote fields no longer exist on the model."""
        doc = parse_blog(_read("blog_full.md"))
        for name in ["topic", "update_at", "link"]:
            assert not hasattr(doc.metadata, name)
            assert not hasattr(doc.prop, name)
        assert not hasattr(doc.prop, "author")
        assert not hasattr(doc.prop, "toc")

    def test_h1_with_extra_spaces_trimmed(self):
        doc = parse_blog(_read("blog_h1_extra_spaces.md"))
        assert doc.prop.h1.value == "测试标题"
        assert doc.prop.h1.raw == "测试标题   "


# ============================================================================
# parse_blog: each field MISSING
# ============================================================================


class TestParseBlogFieldMissing:
    def test_no_frontmatter_all_metadata_missing(self):
        doc = parse_blog(_read("blog_no_frontmatter.md"))
        for name in BLOG_METADATA_FIELDS:
            assert getattr(doc.metadata, name).is_missing, name
        assert doc.prop.h1.is_valid
        assert doc.prop.body.is_valid

    def test_frontmatter_without_known_keys(self):
        """Unknown keys are ignored; every known field is MISSING."""
        doc = parse_blog(_read("blog_frontmatter_no_blog_id.md"))
        for name in BLOG_METADATA_FIELDS:
            assert getattr(doc.metadata, name).is_missing, name
        assert doc.prop.h1.is_valid

    @pytest.mark.parametrize(
        "filename, field",
        [
            ("blog_no_description.md", "description"),
            ("blog_no_author.md", "author"),
            ("blog_no_created_at.md", "created_at"),
            ("blog_no_updated_at.md", "updated_at"),
        ],
    )
    def test_single_field_missing(self, filename: str, field: str):
        doc = parse_blog(_read(filename))
        for name in BLOG_METADATA_FIELDS:
            f = getattr(doc.metadata, name)
            if name == field:
                assert f.is_missing, name
                assert f.raw is None
                assert f.value is None
            else:
                assert f.is_valid, name

    def test_h1_missing(self):
        doc = parse_blog(_read("blog_no_h1.md"))
        assert doc.prop.h1.is_missing
        assert doc.metadata.blog_id.is_valid
        assert doc.prop.body.is_valid
        assert "一段正文" in doc.prop.body.value

    def test_body_missing(self):
        doc = parse_blog(_read("blog_no_body.md"))
        assert doc.prop.body.is_missing
        assert doc.prop.h1.is_valid

    def test_empty_text_all_missing(self):
        doc = parse_blog(_read("blog_empty.md"))
        for name in BLOG_METADATA_FIELDS:
            assert getattr(doc.metadata, name).is_missing, name
        assert doc.prop.h1.is_missing
        assert doc.prop.body.is_missing


# ============================================================================
# parse_blog: each field INVALID
# ============================================================================


class TestParseBlogFieldInvalid:
    def test_blog_id_invalid_charset(self):
        doc = parse_blog(_read("blog_invalid_blog_id_charset.md"))
        f = doc.metadata.blog_id
        assert f.is_invalid
        assert f.raw == "E3Wq8VmFdVcSgCC0"
        assert f.value is None
        assert "blog_id" in f.error

    def test_blog_id_invalid_length(self):
        doc = parse_blog(_read("blog_invalid_blog_id_length.md"))
        assert doc.metadata.blog_id.is_invalid
        assert doc.metadata.blog_id.raw == "tooshort"

    def test_description_empty(self):
        doc = parse_blog(_read("blog_empty_description.md"))
        f = doc.metadata.description
        assert f.is_invalid
        assert f.raw == ""
        assert "empty description" in f.error

    def test_description_not_a_string(self):
        doc = parse_blog(_read("blog_non_string_description.md"))
        f = doc.metadata.description
        assert f.is_invalid
        assert f.value is None
        assert "not a string" in f.error
        assert f.raw == "['a', 'b']"

    @pytest.mark.parametrize(
        "line, status, value",
        [
            ("", "valid", False),
            ("draft: true\n", "valid", True),
            ("draft: false\n", "valid", False),
            ("draft: maybe\n", "invalid", None),
        ],
    )
    def test_draft(self, line, status, value):
        doc = parse_blog(f"---\nblog_id: E3Wq8VmFdVcSgCCU\n{line}---\n\n# T\n")
        assert doc.metadata.draft.status.value == status
        assert doc.metadata.draft.value is value
        assert doc.metadata.is_draft is (value is True)

    def test_author_blank(self):
        doc = parse_blog(_read("blog_empty_author.md"))
        assert doc.metadata.author.is_invalid
        assert "empty author" in doc.metadata.author.error

    def test_author_not_a_string(self):
        """``author: 123`` loads as an int and is rejected, not coerced."""
        doc = parse_blog(_read("blog_non_string_author.md"))
        f = doc.metadata.author
        assert f.is_invalid
        assert f.raw == "123"
        assert "author is not a string" in f.error

    def test_created_at_garbage(self):
        doc = parse_blog(_read("blog_invalid_created_at.md"))
        f = doc.metadata.created_at
        assert f.is_invalid
        assert f.value is None
        assert f.raw == "not-a-date"
        assert "created_at" in f.error
        assert "YYYY-MM-DD" in f.error
        assert doc.metadata.updated_at.is_valid

    def test_updated_at_wrong_format(self):
        doc = parse_blog(_read("blog_invalid_updated_at_format.md"))
        f = doc.metadata.updated_at
        assert f.is_invalid
        assert f.value is None
        assert f.raw == "2026/05/14"
        assert "updated_at" in f.error

    def test_datetime_rejected(self):
        """Unquoted datetimes load as ``datetime`` and are rejected."""
        doc = parse_blog(_read("blog_datetime_rejected.md"))
        for name in ["created_at", "updated_at"]:
            f = getattr(doc.metadata, name)
            assert f.is_invalid, name
            assert f.value is None
            assert "without a time" in f.error
            assert name in f.error

    def test_h1_empty_text(self):
        doc = parse_blog(_read("blog_empty_h1.md"))
        assert doc.prop.h1.is_invalid
        assert doc.prop.h1.error == "empty H1"


# ============================================================================
# Front matter edge cases
# ============================================================================


class TestFrontmatter:
    def test_yaml_error_makes_every_field_invalid(self):
        doc = parse_blog(_read("blog_frontmatter_yaml_error.md"))
        for name in BLOG_METADATA_FIELDS:
            f = getattr(doc.metadata, name)
            assert f.is_invalid, name
            assert f.raw is None
            assert f.error.startswith("front matter is not valid YAML")
        # The H1 and body after the block are still parsed.
        assert doc.prop.h1.value == "测试标题"
        assert doc.prop.body.is_valid

    def test_non_mapping_makes_every_field_invalid(self):
        doc = parse_blog(_read("blog_frontmatter_not_mapping.md"))
        for name in BLOG_METADATA_FIELDS:
            f = getattr(doc.metadata, name)
            assert f.is_invalid, name
            assert f.error == "front matter is not a YAML mapping"
        assert doc.prop.h1.is_valid

    @pytest.mark.parametrize(
        "text",
        [
            "---\n42\n---\n\n# T\n",
            "---\nplain text\n---\n\n# T\n",
        ],
    )
    def test_scalar_front_matter_is_not_a_mapping(self, text: str):
        doc = parse_blog(text)
        assert doc.metadata.blog_id.is_invalid
        assert doc.metadata.blog_id.error == "front matter is not a YAML mapping"

    def test_empty_block_all_missing(self):
        """``---`` directly followed by ``---`` is an empty mapping, not an error."""
        doc = parse_blog(_read("blog_frontmatter_empty.md"))
        for name in BLOG_METADATA_FIELDS:
            assert getattr(doc.metadata, name).is_missing, name
        assert doc.prop.h1.value == "测试标题"

    def test_not_closed_treated_as_no_frontmatter(self):
        doc = parse_blog(_read("blog_frontmatter_not_closed.md"))
        assert doc.metadata.blog_id.is_missing
        # Nothing was consumed, so the whole file is the body.
        assert doc.prop.h1.is_missing
        assert doc.prop.body.value.startswith("---\nblog_id:")

    def test_unquoted_dates_accepted(self):
        doc = parse_blog(_read("blog_unquoted_dates.md"))
        assert doc.metadata.created_at.is_valid
        assert doc.metadata.created_at.value == date(2026, 5, 1)
        assert doc.metadata.created_at.raw == "2026-05-01"
        assert doc.metadata.updated_at.is_valid
        assert doc.metadata.updated_at.value == date(2026, 5, 14)

    def test_digit_only_blog_id(self):
        """A digit-only blog_id loads as an int in YAML; it is compared as text."""
        doc = parse_blog(_read("blog_digit_only_blog_id.md"))
        f = doc.metadata.blog_id
        assert f.is_valid
        assert f.value == "2345678923456789"
        assert f.raw == "2345678923456789"

    def test_quoted_blog_id(self):
        doc = parse_blog(f'---\nblog_id: "{VALID_BLOG_ID}"\n---\n\n# T\n')
        assert doc.metadata.blog_id.value == VALID_BLOG_ID

    def test_description_is_stripped(self):
        doc = parse_blog('---\ndescription: "  有空格  "\n---\n\n# T\n')
        assert doc.metadata.description.value == "有空格"
        assert doc.metadata.description.raw == "  有空格  "

    def test_crlf_line_endings(self):
        text = (
            f"---\r\nblog_id: {VALID_BLOG_ID}\r\nupdated_at: 2026-05-14\r\n---\r\n"
            "\r\n# T\r\n\r\nbody\r\n"
        )
        doc = parse_blog(text)
        assert doc.metadata.blog_id.value == VALID_BLOG_ID
        assert doc.metadata.updated_at.value == date(2026, 5, 14)
        assert doc.prop.h1.value == "T"
        assert doc.prop.body.value == "\r\nbody\r\n"

    def test_frontmatter_must_start_on_first_line(self):
        doc = parse_blog(f"\n---\nblog_id: {VALID_BLOG_ID}\n---\n\n# T\n")
        assert doc.metadata.blog_id.is_missing


# ============================================================================
# Body
# ============================================================================


class TestBody:
    def test_body_byte_exact_with_complex_content(self):
        text = _read("blog_complex_body.md")
        doc = parse_blog(text)
        body = doc.prop.body.value
        assert doc.prop.body.is_valid
        assert text.endswith(body)
        assert body.startswith("\n## 1. 代码块")
        assert "```python\ndef f(x):\n    return x * 2\n```" in body
        assert "```mermaid" in body
        assert "| a | b |" in body

    def test_body_is_everything_after_h1(self):
        doc = parse_blog("---\nblog_id: x\n---\n\n\n# T\nline 1\n\n  line 2  \n")
        assert doc.prop.body.value == "line 1\n\n  line 2  \n"

    def test_ai_reader_link_in_body_is_invalid(self):
        doc = parse_blog(_read("blog_ai_reader_link.md"))
        f = doc.prop.body
        assert f.is_invalid
        assert f.status == FieldStatusEnum.INVALID
        assert "AI reader" in f.error
        # The value is kept so the emitter can write the body back unchanged.
        assert f.value is not None
        assert AI_READER_BASE_URL in f.value
        assert f.raw == f.value
        assert doc.metadata.blog_id.is_valid

    def test_ai_reader_link_in_subgroup_body_is_invalid(self):
        text = (
            f"---\nblog_id: {SUBGROUP_BLOG_ID}\n---\n\n# T\n\n"
            f"[AI]({AI_READER_BASE_URL}abc)\n\n## 文章目录\n\n- [a](https://example.com/a)\n"
        )
        doc = parse_subgroup(text)
        assert doc.prop.body.is_invalid
        assert doc.prop.toc.is_valid

    def test_ai_reader_link_in_group_body_is_invalid(self):
        doc = parse_group(f"# G\n\n[AI]({AI_READER_BASE_URL}abc)\n")
        assert doc.prop.body.is_invalid


# ============================================================================
# parse_subgroup
# ============================================================================


class TestParseSubGroup:
    def test_happy_path(self):
        doc = parse_subgroup(_read("subgroup_full.md"))
        md = doc.metadata
        assert md.blog_id.value == SUBGROUP_BLOG_ID
        assert md.description.value == "SubGroup 描述"
        assert md.created_at.value == date(2026, 5, 1)
        assert md.updated_at.value == date(2026, 5, 14)
        assert not hasattr(md, "author")
        assert doc.prop.h1.value == "SubGroup 标题"

    def test_toc_parsed(self):
        doc = parse_subgroup(_read("subgroup_full.md"))
        assert doc.prop.toc.is_valid
        assert doc.prop.toc.value == [
            Link(title="文章一", url="https://example.com/a"),
            Link(title="文章二", url="https://example.com/b"),
        ]
        assert doc.prop.toc.raw == (
            "- [文章一](https://example.com/a)\n- [文章二](https://example.com/b)"
        )

    def test_body_is_content_before_toc(self):
        doc = parse_subgroup(_read("subgroup_full.md"))
        assert doc.prop.body.is_valid
        assert doc.prop.body.value == "\n介绍文字.\n\n"
        assert "文章目录" not in doc.prop.body.value

    def test_toc_missing_when_no_heading(self):
        doc = parse_subgroup(_read("subgroup_no_toc_heading.md"))
        assert doc.prop.toc.is_missing
        assert "只有介绍" in doc.prop.body.value

    def test_toc_empty_list_when_heading_but_no_entries(self):
        doc = parse_subgroup(_read("subgroup_empty_toc.md"))
        assert doc.prop.toc.is_valid
        assert doc.prop.toc.value == []
        assert doc.prop.toc.raw == ""

    def test_toc_ignores_non_link_lines(self):
        doc = parse_subgroup(_read("subgroup_toc_with_non_link_lines.md"))
        assert doc.prop.toc.value == [Link(title="文章一", url="https://example.com/a")]
        assert "这不是链接" in doc.prop.toc.raw

    def test_only_toc_blank_body_is_missing(self):
        """A body that is only blank lines counts as empty."""
        doc = parse_subgroup(_read("subgroup_only_toc.md"))
        assert doc.prop.body.is_missing
        assert len(doc.prop.toc.value) == 1

    def test_whitespace_only_blog_body_is_missing(self):
        doc = parse_blog("---\nblog_id: KiD5drreWe3gqKtd\n---\n\n# T\n\n   \n\n")
        assert doc.prop.body.is_missing

    def test_toc_heading_right_after_h1_body_missing(self):
        doc = parse_subgroup("# T\n## 文章目录\n- [a](https://example.com/a)\n")
        assert doc.prop.body.is_missing
        assert doc.prop.toc.value == [Link(title="a", url="https://example.com/a")]

    def test_trailing_quote_kept_in_body(self):
        text = (
            f"---\nblog_id: {SUBGROUP_BLOG_ID}\n---\n\n"
            "# T\n\n正文.\n\n> 参考 [某文档](https://example.com/doc)\n\n"
            "## 文章目录\n\n- [a](https://example.com/a)\n"
        )
        doc = parse_subgroup(text)
        assert "某文档" in doc.prop.body.value
        assert len(doc.prop.toc.value) == 1

    def test_yaml_error(self):
        doc = parse_subgroup(_read("subgroup_frontmatter_yaml_error.md"))
        for name in SUBGROUP_METADATA_FIELDS:
            f = getattr(doc.metadata, name)
            assert f.is_invalid, name
            assert "not valid YAML" in f.error
        assert doc.prop.h1.value == "SubGroup 标题"

    def test_no_frontmatter(self):
        doc = parse_subgroup(_read("subgroup_no_frontmatter.md"))
        for name in SUBGROUP_METADATA_FIELDS:
            assert getattr(doc.metadata, name).is_missing, name
        assert doc.prop.h1.is_valid
        assert doc.prop.toc.is_missing

    def test_subgroup_ignores_author_key(self):
        doc = parse_subgroup(
            f'---\nblog_id: {SUBGROUP_BLOG_ID}\nauthor: "x"\n---\n# T\n'
        )
        assert doc.metadata.blog_id.is_valid
        assert not hasattr(doc.metadata, "author")

    def test_empty_text(self):
        doc = parse_subgroup(_read("subgroup_empty.md"))
        for name in SUBGROUP_METADATA_FIELDS:
            assert getattr(doc.metadata, name).is_missing, name
        assert doc.prop.h1.is_missing
        assert doc.prop.body.is_missing
        assert doc.prop.toc.is_missing


# ============================================================================
# parse_group
# ============================================================================


class TestParseGroup:
    def test_happy_path(self):
        doc = parse_group(_read("group_full.md"))
        assert not hasattr(doc, "metadata")
        assert not hasattr(doc.prop, "toc")
        assert doc.prop.h1.value == "Group 标题"
        assert doc.prop.body.is_valid
        assert doc.prop.body.value == "\n这是 group 的介绍文字.\n"

    def test_empty_text(self):
        doc = parse_group(_read("group_empty.md"))
        assert doc.prop.h1.is_missing
        assert doc.prop.body.is_missing

    def test_ignores_frontmatter(self):
        """A front matter block, even broken YAML, is skipped and never reported."""
        doc = parse_group(_read("group_with_frontmatter.md"))
        assert doc.prop.h1.value == "Group 标题"
        assert doc.prop.body.is_valid
        assert doc.prop.body.value == "\n正文.\n"
        assert "blog_id" not in doc.prop.body.value


# ============================================================================
# The real sample files
# ============================================================================


class TestParseRealFiles:
    def test_real_blog(self):
        path = _SAMPLE_SUBGROUP_DIR / "01-markdown-rendering-showcase" / "README.md"
        doc = parse_blog(path.read_text(encoding="utf-8"))
        md = doc.metadata
        for name in BLOG_METADATA_FIELDS:
            assert getattr(md, name).is_valid, name
        assert md.blog_id.value == "KiD5drreWe3gqKtd"
        assert md.author.value == "UbdemoAuthor"
        assert md.description.value.startswith("用一篇短文")
        assert md.created_at.value == date(2026, 11, 29)
        assert md.updated_at.value == date(2026, 11, 29)
        assert doc.prop.h1.value == "示例文章一: Markdown 渲染特性一览"
        assert doc.prop.body.is_valid

    def test_real_subgroup(self):
        path = _SAMPLE_SUBGROUP_DIR / "README.md"
        doc = parse_subgroup(path.read_text(encoding="utf-8"))
        md = doc.metadata
        for name in SUBGROUP_METADATA_FIELDS:
            assert getattr(md, name).is_valid, name
        assert md.blog_id.value == "FuGJGUQsbWRiHawb"
        assert md.created_at.value == date(2026, 11, 29)
        assert doc.prop.h1.value == "示例主题一"
        assert doc.prop.body.is_valid
        assert "合集页" in doc.prop.body.value
        assert "## 文章目录" not in doc.prop.body.value
        assert doc.prop.toc.is_valid
        # The TOC domain and prefix follow whatever mise.toml held at the last
        # ``update-subgroup`` real-run, so only the title and the page path are
        # pinned here.
        [link] = doc.prop.toc.value
        assert link.title == "示例文章一: Markdown 渲染特性一览"
        assert link.url.startswith("https://")
        assert link.url.endswith("/KiD5drreWe3gqKtd/index.html")


class TestFrontmatterError:
    def test_none_for_valid_or_absent(self):
        assert frontmatter_error("---\nblog_id: KiD5drreWe3gqKtd\n---\n\n# T\n") is None
        assert frontmatter_error("# T\n") is None

    def test_reports_yaml_error(self):
        assert "not valid YAML" in frontmatter_error(
            "---\ndescription: a: b\n---\n\n# T\n"
        )

    def test_impossible_date_does_not_raise(self):
        """PyYAML raises ValueError for 2026-13-40; the parser must not."""
        doc = parse_blog(
            "---\nblog_id: KiD5drreWe3gqKtd\ncreated_at: 2026-13-40\n---\n\n# T\n"
        )
        assert doc.metadata.created_at.is_invalid
        assert "not valid YAML" in frontmatter_error(
            "---\ncreated_at: 2026-13-40\n---\n\n# T\n"
        )


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m23_parser",
        preview=False,
    )

# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.parser`` 的 parse_group / parse_subgroup / parse_blog.

所有测试输入均来自 ``tests/data/parser/*.md`` 文件,
方便人类直接用编辑器打开查看排版.

测试组织:
- TestParseBlogHappyPath: Blog 完整合规文档的快乐路径.
- TestParseBlogFieldMissing: Blog 单字段 MISSING.
- TestParseBlogFieldInvalid: Blog 单字段 INVALID.
- TestBodyPreservation: body 字节级保留.
- TestQuirks: 重复 quote 行 / 未知 quote 键 / frontmatter 未闭合 等边界.
- TestParseSubGroup: SubGroup 解析 (含 toc).
- TestTocParsing: 文章目录 解析细节.
- TestParseGroup: Group 解析.
- TestParseRealFiles: 对真实仓库文件的 parse.
"""

from datetime import date
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.models import Link
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_group
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup

_DATA_DIR = Path(__file__).parent / "data" / "parser"

VALID_BLOG_ID = "E3Wq8VmFdVcSgCCU"
LINK_URL = (
    "https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/E3Wq8VmFdVcSgCCU/index.html"
)
SUBGROUP_BLOG_ID = "d7j97HkT3bbkSv77"
SUBGROUP_LINK_URL = (
    "https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/d7j97HkT3bbkSv77/index.html"
)


def _read(name: str) -> str:
    return (_DATA_DIR / name).read_text(encoding="utf-8")


# ============================================================================
# parse_blog — Happy path
# ============================================================================


class TestParseBlogHappyPath:
    def test_full_blog_all_fields_valid(self):
        doc = parse_blog(_read("blog_full.md"))
        assert doc.metadata.blog_id.is_valid
        assert doc.metadata.blog_id.value == VALID_BLOG_ID
        assert doc.prop.h1.is_valid
        assert doc.prop.h1.value == "测试标题"
        assert doc.prop.topic.is_valid
        assert doc.prop.topic.value == "测试主题"
        assert doc.prop.author.is_valid
        assert doc.prop.author.value == "UbdemoAuthor"
        assert doc.prop.update_at.is_valid
        assert doc.prop.update_at.value == date(2026, 5, 14)
        assert doc.prop.link.is_valid
        assert doc.prop.link.value == Link(title=LINK_URL, url=LINK_URL)

    def test_link_has_title_and_url(self):
        doc = parse_blog(_read("blog_full.md"))
        assert doc.prop.link.value.title == LINK_URL
        assert doc.prop.link.value.url == LINK_URL

    def test_body_is_valid(self):
        doc = parse_blog(_read("blog_full.md"))
        assert doc.prop.body.is_valid
        assert "正文" in doc.prop.body.value


# ============================================================================
# parse_blog — Each-field MISSING
# ============================================================================


class TestParseBlogFieldMissing:
    def test_blog_id_missing_when_no_frontmatter(self):
        doc = parse_blog(_read("blog_no_frontmatter.md"))
        assert doc.metadata.blog_id.is_missing
        assert doc.prop.h1.is_valid

    def test_blog_id_missing_when_frontmatter_has_no_blog_id(self):
        doc = parse_blog(_read("blog_frontmatter_no_blog_id.md"))
        assert doc.metadata.blog_id.is_missing

    def test_h1_missing(self):
        doc = parse_blog(_read("blog_no_h1.md"))
        assert doc.prop.h1.is_missing
        assert doc.prop.topic.is_valid
        assert doc.prop.link.is_valid

    def test_topic_missing(self):
        doc = parse_blog(_read("blog_no_topic.md"))
        assert doc.prop.topic.is_missing

    def test_author_missing(self):
        doc = parse_blog(_read("blog_no_author.md"))
        assert doc.prop.author.is_missing

    def test_update_at_missing(self):
        doc = parse_blog(_read("blog_no_update_at.md"))
        assert doc.prop.update_at.is_missing

    def test_link_missing(self):
        doc = parse_blog(_read("blog_no_link.md"))
        assert doc.prop.link.is_missing

    def test_empty_text_all_missing(self):
        doc = parse_blog(_read("blog_empty.md"))
        assert doc.metadata.blog_id.is_missing
        assert doc.prop.h1.is_missing
        assert doc.prop.topic.is_missing
        assert doc.prop.author.is_missing
        assert doc.prop.update_at.is_missing
        assert doc.prop.link.is_missing
        assert doc.prop.body.is_missing


# ============================================================================
# parse_blog — Each-field INVALID
# ============================================================================


class TestParseBlogFieldInvalid:
    def test_blog_id_invalid_charset(self):
        doc = parse_blog(_read("blog_invalid_blog_id_charset.md"))
        assert doc.metadata.blog_id.is_invalid
        assert doc.metadata.blog_id.raw == "0000000000000000"
        assert doc.metadata.blog_id.error is not None
        assert "blog_id" in doc.metadata.blog_id.error

    def test_blog_id_invalid_length(self):
        doc = parse_blog(_read("blog_invalid_blog_id_length.md"))
        assert doc.metadata.blog_id.is_invalid
        assert doc.metadata.blog_id.raw == "tooshort"

    def test_topic_invalid_empty(self):
        doc = parse_blog(_read("blog_empty_topic.md"))
        assert doc.prop.topic.is_invalid
        assert "empty" in doc.prop.topic.error

    def test_h1_invalid_empty_text(self):
        doc = parse_blog(_read("blog_empty_h1.md"))
        assert doc.prop.h1.is_invalid

    def test_update_at_invalid_date(self):
        doc = parse_blog(_read("blog_invalid_update_at_format.md"))
        assert doc.prop.update_at.is_invalid
        assert doc.prop.update_at.value is None
        assert "date" in doc.prop.update_at.error.lower()

    def test_update_at_invalid_garbage(self):
        doc = parse_blog(_read("blog_invalid_update_at_garbage.md"))
        assert doc.prop.update_at.is_invalid
        assert doc.prop.update_at.value is None

    def test_link_invalid_not_http(self):
        doc = parse_blog(_read("blog_invalid_link_not_http.md"))
        assert doc.prop.link.is_invalid
        assert "http" in doc.prop.link.error.lower()

    def test_link_invalid_not_markdown_link(self):
        doc = parse_blog(_read("blog_invalid_link_not_markdown.md"))
        assert doc.prop.link.is_invalid
        assert "markdown link" in doc.prop.link.error.lower()


# ============================================================================
# Body preservation
# ============================================================================


class TestBodyPreservation:
    def test_body_byte_exact_with_complex_content(self):
        text = _read("blog_complex_body.md")
        doc = parse_blog(text)
        assert doc.prop.body.is_valid
        assert "代码块" in doc.prop.body.value
        assert "```python" in doc.prop.body.value
        assert "```mermaid" in doc.prop.body.value
        assert "| a | b |" in doc.prop.body.value

    def test_body_missing_when_no_content_after_head(self):
        doc = parse_blog(_read("blog_no_body.md"))
        assert doc.prop.body.is_missing


# ============================================================================
# Quirks / 边界
# ============================================================================


class TestQuirks:
    def test_duplicate_blockquote_lines_only_first_wins(self):
        doc = parse_blog(_read("blog_duplicate_quote.md"))
        assert doc.prop.topic.value == "第一次"

    def test_unknown_quote_key_is_ignored(self):
        doc = parse_blog(_read("blog_unknown_quote_key.md"))
        assert doc.prop.topic.is_valid
        assert doc.prop.topic.value == "测试主题"

    def test_frontmatter_not_closed_treated_as_no_frontmatter(self):
        doc = parse_blog(_read("blog_frontmatter_not_closed.md"))
        assert doc.metadata.blog_id.is_missing

    def test_h1_with_extra_spaces_trimmed(self):
        doc = parse_blog(_read("blog_h1_extra_spaces.md"))
        assert doc.prop.h1.value == "测试标题"

    def test_chinese_colon_in_quote_field(self):
        doc = parse_blog(_read("blog_chinese_colon.md"))
        assert doc.prop.topic.value == "测试主题"


# ============================================================================
# TOC parsing
# ============================================================================


class TestTocParsing:
    def test_toc_parsed_from_subgroup(self):
        doc = parse_subgroup(_read("subgroup_full.md"))
        assert doc.prop.toc.is_valid
        assert len(doc.prop.toc.value) == 2
        assert doc.prop.toc.value[0] == Link(
            title="文章一", url="https://example.com/a"
        )
        assert doc.prop.toc.value[1] == Link(
            title="文章二", url="https://example.com/b"
        )

    def test_toc_missing_when_no_heading(self):
        doc = parse_subgroup(_read("subgroup_no_toc_heading.md"))
        assert doc.prop.toc.is_missing

    def test_toc_empty_list_when_heading_but_no_entries(self):
        doc = parse_subgroup(_read("subgroup_empty_toc.md"))
        assert doc.prop.toc.is_valid
        assert doc.prop.toc.value == []

    def test_toc_ignores_non_link_lines(self):
        doc = parse_subgroup(_read("subgroup_toc_with_non_link_lines.md"))
        assert len(doc.prop.toc.value) == 1

    def test_body_is_content_before_toc(self):
        doc = parse_subgroup(_read("subgroup_full.md"))
        assert doc.prop.body.is_valid
        assert "介绍文字" in doc.prop.body.value
        assert "文章目录" not in doc.prop.body.value

    def test_group_has_no_toc_field(self):
        doc = parse_group(_read("group_full.md"))
        assert not hasattr(doc.prop, "toc")

    def test_blog_has_no_toc_field(self):
        doc = parse_blog(_read("blog_full.md"))
        assert not hasattr(doc.prop, "toc")


# ============================================================================
# body 末尾的引用块
# ============================================================================


class TestTrailingQuote:
    def test_last_line_plain_quote_kept_in_body(self):
        """body 最后一行是普通引用块链接时, 原样留在 body 里."""
        text = (
            "---\nblog_id: d7j97HkT3bbkSv77\n---\n\n"
            "# T\n\n正文.\n\n> 参考 [某文档](https://example.com/doc)\n\n"
            "## 文章目录\n\n- [a](https://example.com/a)\n"
        )
        doc = parse_subgroup(text)
        assert "某文档" in doc.prop.body.value


# ============================================================================
# parse_subgroup
# ============================================================================


class TestParseSubGroup:
    def test_happy_path(self):
        doc = parse_subgroup(_read("subgroup_full.md"))
        assert doc.metadata.blog_id.is_valid
        assert doc.metadata.blog_id.value == SUBGROUP_BLOG_ID
        assert doc.prop.h1.is_valid
        assert doc.prop.h1.value == "SubGroup 标题"
        assert doc.prop.link.is_valid
        assert doc.prop.link.value.url == SUBGROUP_LINK_URL
        assert doc.prop.topic.is_missing
        assert doc.prop.update_at.is_missing

    def test_empty_text(self):
        doc = parse_subgroup(_read("subgroup_empty.md"))
        assert doc.metadata.blog_id.is_missing
        assert doc.prop.h1.is_missing
        assert doc.prop.link.is_missing
        assert doc.prop.toc.is_missing

    def test_real_subgroup(self):
        real = (
            Path(__file__).parent.parent
            / "blogs"
            / "sample-group"
            / "sample-subgroup"
            / "README.md"
        )
        doc = parse_subgroup(real.read_text(encoding="utf-8"))
        assert doc.metadata.blog_id.is_valid
        assert doc.metadata.blog_id.value == "FuGJGUQsbWRiHawb"
        assert doc.prop.h1.is_valid
        assert doc.prop.link.is_valid
        assert doc.prop.link.value.url == (
            "https://ubdemo-blogs.example.com/"
            "ubdemo-prefix/blogs/FuGJGUQsbWRiHawb/index.html"
        )
        assert doc.prop.toc.is_valid
        assert len(doc.prop.toc.value) >= 1
        assert doc.prop.body.is_valid
        assert "合集页" in doc.prop.body.value


# ============================================================================
# parse_group
# ============================================================================


class TestParseGroup:
    def test_happy_path(self):
        doc = parse_group(_read("group_full.md"))
        assert not hasattr(doc, "metadata")
        assert doc.prop.h1.is_valid
        assert doc.prop.h1.value == "Group 标题"
        assert doc.prop.body.is_valid
        assert "介绍文字" in doc.prop.body.value

    def test_empty_text(self):
        doc = parse_group(_read("group_empty.md"))
        assert doc.prop.h1.is_missing
        assert doc.prop.body.is_missing

    def test_ignores_frontmatter_and_blockquote(self):
        """Group parser 忽略 frontmatter 和 blockquote, 它们只是 body 的一部分."""
        doc = parse_group(_read("group_with_frontmatter.md"))
        assert doc.prop.h1.is_valid
        assert doc.prop.h1.value == "Group 标题"


# ============================================================================
# parse against real files
# ============================================================================


class TestParseRealFiles:
    def test_real_blog(self):
        real = (
            Path(__file__).parent.parent
            / "blogs"
            / "sample-group"
            / "sample-subgroup"
            / "01-markdown-rendering-showcase"
            / "README.md"
        )
        doc = parse_blog(real.read_text(encoding="utf-8"))
        assert doc.metadata.blog_id.is_valid
        assert doc.metadata.blog_id.value == "KiD5drreWe3gqKtd"
        assert doc.prop.h1.is_valid
        assert doc.prop.topic.is_valid
        assert doc.prop.author.is_valid
        assert doc.prop.update_at.is_valid
        assert doc.prop.link.is_valid
        assert doc.prop.link.value.url == (
            "https://ubdemo-blogs.example.com/"
            "ubdemo-prefix/blogs/KiD5drreWe3gqKtd/index.html"
        )
        assert doc.prop.body.is_valid


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.parser",
        preview=False,
    )

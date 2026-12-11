# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.emitter`` 的 emit_group / emit_subgroup / emit_blog.

所有测试输入均来自 ``tests/data/emitter/*_before.md``,
期望输出来自 ``tests/data/emitter/*_after.md``,
实际输出写入 ``tests/data/emitter/tmp/output/`` 方便人类 diff 观察.

测试组织:
- TestEmitBlogRoundtrip: Blog 完整文档 parse→emit 往返.
- TestEmitBlogPartialFields: Blog 部分字段缺失的 emit.
- TestEmitBlogNormalization: Blog emit 时的格式归一化 (如 H1 去尾空格).
- TestEmitSubGroupRoundtrip: SubGroup parse→emit 往返.
- TestEmitSubGroupVariants: SubGroup 无 TOC / 空 TOC.
- TestEmitGroupRoundtrip: Group parse→emit 往返.
- TestEmitGroupVariants: Group 无 body.
- TestEmitRealFiles: 对真实仓库文件的 parse→emit roundtrip.
"""

from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.emitter import emit_blog
from cookiecutter_pywf_unlisted_blog_demo.emitter import emit_group
from cookiecutter_pywf_unlisted_blog_demo.emitter import emit_subgroup
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_group
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup

_DATA_DIR = Path(__file__).parent / "data" / "emitter"
_OUTPUT_DIR = _DATA_DIR / "tmp" / "output"


def _read(name: str) -> str:
    return (_DATA_DIR / name).read_text(encoding="utf-8")


def _write_output(name: str, content: str) -> None:
    """将 emit 结果写入 tmp/output/ 方便人类观察."""
    _OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (_OUTPUT_DIR / name).write_text(content, encoding="utf-8")


def _assert_emit(before_name: str, after_name: str, parse_fn, emit_fn) -> str:
    """通用: 读 before → parse → emit → 写 output → 与 after 对比."""
    before = _read(before_name)
    expected = _read(after_name)
    doc = parse_fn(before)
    result = emit_fn(doc)
    output_name = before_name.replace("_before.md", ".md")
    _write_output(output_name, result)
    assert result == expected
    return result


# ============================================================================
# Blog — roundtrip
# ============================================================================


class TestEmitBlogRoundtrip:
    def test_full_blog(self):
        _assert_emit("blog_full_before.md", "blog_full_after.md", parse_blog, emit_blog)


# ============================================================================
# Blog — partial fields
# ============================================================================


class TestEmitBlogPartialFields:
    def test_no_author(self):
        result = _assert_emit(
            "blog_no_author_before.md",
            "blog_no_author_after.md",
            parse_blog,
            emit_blog,
        )
        assert "**作者**" not in result

    def test_no_topic(self):
        result = _assert_emit(
            "blog_no_topic_before.md",
            "blog_no_topic_after.md",
            parse_blog,
            emit_blog,
        )
        assert "**主题**" not in result

    def test_minimal_only_blog_id_and_h1(self):
        result = _assert_emit(
            "blog_minimal_before.md",
            "blog_minimal_after.md",
            parse_blog,
            emit_blog,
        )
        assert "> -" not in result
        assert "blog_id: E3Wq8VmFdVcSgCCU" in result
        assert "# 标题" in result


# ============================================================================
# Blog — normalization
# ============================================================================


class TestEmitBlogNormalization:
    def test_h1_trailing_spaces_stripped(self):
        """before 的 H1 有尾部空格, after 被归一化去掉."""
        result = _assert_emit(
            "blog_h1_normalized_before.md",
            "blog_h1_normalized_after.md",
            parse_blog,
            emit_blog,
        )
        assert "# 测试标题\n" in result
        assert "# 测试标题   " not in result


# ============================================================================
# SubGroup — roundtrip
# ============================================================================


class TestEmitSubGroupRoundtrip:
    def test_full_subgroup(self):
        _assert_emit(
            "subgroup_full_before.md",
            "subgroup_full_after.md",
            parse_subgroup,
            emit_subgroup,
        )


# ============================================================================
# SubGroup — variants
# ============================================================================


class TestEmitSubGroupVariants:
    def test_no_toc(self):
        result = _assert_emit(
            "subgroup_no_toc_before.md",
            "subgroup_no_toc_after.md",
            parse_subgroup,
            emit_subgroup,
        )
        assert "## 文章目录" not in result
        assert "介绍文字" in result

    def test_empty_toc(self):
        result = _assert_emit(
            "subgroup_empty_toc_before.md",
            "subgroup_empty_toc_after.md",
            parse_subgroup,
            emit_subgroup,
        )
        assert "## 文章目录" in result


# ============================================================================
# Group — roundtrip
# ============================================================================


class TestEmitGroupRoundtrip:
    def test_full_group(self):
        _assert_emit(
            "group_full_before.md",
            "group_full_after.md",
            parse_group,
            emit_group,
        )


# ============================================================================
# Group — variants
# ============================================================================


class TestEmitGroupVariants:
    def test_no_body(self):
        result = _assert_emit(
            "group_no_body_before.md",
            "group_no_body_after.md",
            parse_group,
            emit_group,
        )
        assert result == "# 标题\n"


# ============================================================================
# Real files roundtrip
# ============================================================================


class TestEmitRealFiles:
    def test_real_subgroup_roundtrip(self):
        real = (
            Path(__file__).parent.parent
            / "blogs"
            / "sample-group"
            / "sample-subgroup"
            / "README.md"
        )
        text = real.read_text(encoding="utf-8")
        doc = parse_subgroup(text)
        result = emit_subgroup(doc)
        _write_output("real_subgroup.md", result)
        assert result == text

    def test_real_blog_roundtrip(self):
        real = (
            Path(__file__).parent.parent
            / "blogs"
            / "sample-group"
            / "sample-subgroup"
            / "01-markdown-rendering-showcase"
            / "README.md"
        )
        text = real.read_text(encoding="utf-8")
        doc = parse_blog(text)
        result = emit_blog(doc)
        _write_output("real_blog.md", result)
        assert result == text


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.emitter",
        preview=False,
    )

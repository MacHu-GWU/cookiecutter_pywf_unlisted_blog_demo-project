# -*- coding: utf-8 -*-

"""
Tests for ``cookiecutter_pywf_unlisted_blog_demo.emitter``.

Each case is a pair under ``tests/data/emitter/``: ``<name>_before.md`` is
parsed and emitted, and the result must equal ``<name>_after.md``. Every
``_after.md`` file is canonical, so it must also round-trip unchanged.
"""

from cookiecutter_pywf_unlisted_blog_demo.emitter import emit_blog
from cookiecutter_pywf_unlisted_blog_demo.emitter import emit_group
from cookiecutter_pywf_unlisted_blog_demo.emitter import emit_subgroup
from cookiecutter_pywf_unlisted_blog_demo.emitter import _finish

import pytest

from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_group
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup

_DATA_DIR = Path(__file__).parent / "data" / "emitter"
_DIR_SAMPLE_SUBGROUP = (
    Path(__file__).parent.parent / "blogs" / "sample-group" / "sample-subgroup"
)

_PARSE_EMIT = {
    "blog": (parse_blog, emit_blog),
    "subgroup": (parse_subgroup, emit_subgroup),
    "group": (parse_group, emit_group),
}

_CASES = sorted(
    p.name.removesuffix("_before.md") for p in _DATA_DIR.glob("*_before.md")
)


def _read(name: str) -> str:
    return (_DATA_DIR / name).read_text(encoding="utf-8")


def _emit(name: str, text: str) -> str:
    """Parse and emit ``text`` with the functions of the level ``name`` starts with."""
    parse_fn, emit_fn = _PARSE_EMIT[name.split("_", 1)[0]]
    return emit_fn(parse_fn(text))


def _assert_emit(name: str, tmp_path: Path) -> str:
    """Emit a before file, keep the output in ``tmp_path``, compare to the after file."""
    result = _emit(name, _read(f"{name}_before.md"))
    (tmp_path / f"{name}.md").write_text(result, encoding="utf-8")
    assert result == _read(f"{name}_after.md")
    return result


# ============================================================================
# All fixture pairs
# ============================================================================


def test_fixture_cases_found():
    assert len(_CASES) >= 15
    for name in _CASES:
        assert (_DATA_DIR / f"{name}_after.md").is_file(), name


@pytest.mark.parametrize("name", _CASES)
def test_emit_before_matches_after(name, tmp_path):
    _assert_emit(name, tmp_path)


@pytest.mark.parametrize("name", _CASES)
def test_after_is_canonical(name):
    """A canonical file must survive ``emit(parse(text)) == text``."""
    text = _read(f"{name}_after.md")
    assert _emit(name, text) == text


# ============================================================================
# Blog: front matter
# ============================================================================


class TestEmitBlogFrontmatter:
    def test_key_order_and_quoting(self, tmp_path):
        """Keys are reordered; text and dates are quoted; blog_id stays bare."""
        result = _assert_emit("blog_unquoted_normalized", tmp_path)
        assert result.startswith(
            "---\n"
            "blog_id: E3Wq8VmFdVcSgCCU\n"
            'description: "测试主题"\n'
            'author: "UbdemoAuthor"\n'
            'created_at: "2026-05-01"\n'
            'updated_at: "2026-05-14"\n'
            "---\n"
        )

    def test_url_kept_bare_right_below_blog_id(self):
        """Emitter write-backs (repair, update-subgroup, migrate) keep ``url``."""
        url = "https://blogs.example.com/blogs/E3Wq8VmFdVcSgCCU/index.html"
        text = (
            "---\n"
            'description: "d"\n'
            f"url: {url}\n"
            "blog_id: E3Wq8VmFdVcSgCCU\n"
            "---\n\n# 标题\n"
        )
        result = emit_blog(parse_blog(text))
        assert result.startswith(
            f'---\nblog_id: E3Wq8VmFdVcSgCCU\nurl: {url}\ndescription: "d"\n---\n'
        )
        assert emit_blog(parse_blog(result)) == result

    def test_missing_fields_omitted(self, tmp_path):
        assert "author:" not in _assert_emit("blog_no_author", tmp_path)
        assert "description:" not in _assert_emit("blog_no_description", tmp_path)

    def test_minimal(self, tmp_path):
        result = _assert_emit("blog_minimal", tmp_path)
        assert result == "---\nblog_id: E3Wq8VmFdVcSgCCU\n---\n\n# 标题\n"

    def test_missing_blog_id_written_empty(self, tmp_path):
        """A MISSING blog_id is still written, so repair has a place to fill."""
        result = _assert_emit("blog_missing_blog_id", tmp_path)
        assert "\nblog_id:\n" in result
        assert "created_at" not in result

    def test_no_frontmatter_gets_one(self, tmp_path):
        result = _assert_emit("blog_no_frontmatter", tmp_path)
        assert result == "---\nblog_id:\n---\n\n# 标题\n"

    def test_invalid_fields_preserved(self, tmp_path):
        """INVALID values are written back quoted, never dropped."""
        result = _assert_emit("blog_invalid_preserved", tmp_path)
        assert 'blog_id: "not-a-valid-id"\n' in result
        assert 'description: "   "\n' in result
        assert 'author: "123"\n' in result
        assert 'created_at: "2026-05-01 10:00:00"\n' in result
        assert 'updated_at: "2026/05/14"\n' in result
        doc = parse_blog(result)
        assert doc.metadata.blog_id.is_invalid
        assert doc.metadata.description.is_invalid
        assert doc.metadata.created_at.is_invalid
        assert doc.metadata.updated_at.is_invalid

    def test_description_with_quote_and_colon(self, tmp_path):
        result = _assert_emit("blog_description_quoting", tmp_path)
        expected = 'Python: 一个 "引号" 例子 # 不是注释'
        assert 'description: "Python: 一个 \\"引号\\" 例子 # 不是注释"\n' in result
        assert parse_blog(result).metadata.description.value == expected


# ============================================================================
# Blog: normalization
# ============================================================================


class TestEmitBlogNormalization:
    def test_h1_trailing_spaces_stripped(self, tmp_path):
        result = _assert_emit("blog_h1_normalized", tmp_path)
        assert "# 测试标题\n" in result
        assert "# 测试标题   " not in result


# ============================================================================
# SubGroup
# ============================================================================


class TestEmitSubGroup:
    def test_author_key_dropped(self, tmp_path):
        """A subgroup has no author field, so a stray author key is not written."""
        assert "author" not in _assert_emit("subgroup_author_dropped", tmp_path)

    def test_no_toc(self, tmp_path):
        result = _assert_emit("subgroup_no_toc", tmp_path)
        assert "## 文章目录" not in result
        assert "介绍文字" in result

    def test_empty_toc(self, tmp_path):
        result = _assert_emit("subgroup_empty_toc", tmp_path)
        assert result.endswith("## 文章目录\n\n")


# ============================================================================
# Group
# ============================================================================


class TestEmitGroup:
    def test_no_body(self, tmp_path):
        assert _assert_emit("group_no_body", tmp_path) == "# 标题\n"

    def test_frontmatter_dropped(self, tmp_path):
        """A group has no metadata, so a front matter block is not written back."""
        assert "---" not in _assert_emit("group_frontmatter_dropped", tmp_path)


# ============================================================================
# Internal helpers
# ============================================================================


def test_finish_adds_one_trailing_newline():
    """The templates always end with a newline; this guards the fallback."""
    assert _finish("# 标题") == "# 标题\n"
    assert _finish("# 标题\n") == "# 标题\n"


# ============================================================================
# Real files round trip
# ============================================================================


class TestEmitRealFiles:
    def test_real_subgroup_roundtrip(self):
        text = (_DIR_SAMPLE_SUBGROUP / "README.md").read_text(encoding="utf-8")
        assert emit_subgroup(parse_subgroup(text)) == text

    def test_real_blog_roundtrip(self):
        path = _DIR_SAMPLE_SUBGROUP / "01-markdown-rendering-showcase" / "README.md"
        text = path.read_text(encoding="utf-8")
        assert emit_blog(parse_blog(text)) == text


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.emitter",
        preview=False,
    )

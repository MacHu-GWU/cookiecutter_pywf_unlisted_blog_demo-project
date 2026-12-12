# -*- coding: utf-8 -*-

"""
Tests for ``cookiecutter_pywf_unlisted_blog_demo.m62_init``: creating the README.md
of a Group / SubGroup / Blog.
"""

from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_blog
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_group
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_subgroup

import pytest
from datetime import date

from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_group
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_subgroup
from cookiecutter_pywf_unlisted_blog_demo.m24_emitter import emit_blog
from cookiecutter_pywf_unlisted_blog_demo.m24_emitter import emit_subgroup


class TestInitGroup:
    def test_creates_readme(self, tmp_path):
        readme = init_group(tmp_path / "my-group", h1="My Group")
        assert readme == tmp_path / "my-group" / "README.md"
        assert readme.read_text(encoding="utf-8") == "# My Group\n"

    def test_roundtrip_parse(self, tmp_path):
        readme = init_group(tmp_path / "my-group", h1="My Group")
        doc = parse_group(readme.read_text(encoding="utf-8"))
        assert doc.prop.h1.value == "My Group"
        assert doc.prop.body.is_missing

    def test_creates_parent_dirs(self, tmp_path):
        readme = init_group(tmp_path / "deep" / "nested" / "group", h1="Group")
        assert readme.exists()

    def test_raises_if_exists(self, tmp_path):
        init_group(tmp_path / "my-group", h1="My Group")
        with pytest.raises(FileExistsError, match="already exists"):
            init_group(tmp_path / "my-group", h1="My Group")


class TestInitSubgroup:
    def test_with_description(self, tmp_path):
        readme = init_subgroup(
            tmp_path / "my-subgroup",
            h1="My SubGroup",
            description='A series about: "things".',
        )
        content = readme.read_text(encoding="utf-8")
        doc = parse_subgroup(content)
        today = date.today()
        assert doc.metadata.blog_id.is_valid
        assert doc.metadata.description.value == 'A series about: "things".'
        assert doc.metadata.created_at.value == today
        assert doc.metadata.updated_at.value == today
        assert doc.prop.h1.value == "My SubGroup"
        assert (doc.prop.body.value or "").strip() == ""
        assert doc.prop.toc.is_valid
        assert doc.prop.toc.value == []
        assert "author" not in content
        # the written file is canonical
        assert emit_subgroup(doc) == content

    def test_exact_layout(self, tmp_path):
        readme = init_subgroup(tmp_path / "sg", h1="SG", description="Desc")
        content = readme.read_text(encoding="utf-8")
        blog_id = parse_subgroup(content).metadata.blog_id.value
        today = date.today().isoformat()
        assert content == (
            "---\n"
            f"blog_id: {blog_id}\n"
            'description: "Desc"\n'
            f'created_at: "{today}"\n'
            f'updated_at: "{today}"\n'
            "---\n"
            "\n"
            "# SG\n"
            "\n"
            "## 文章目录\n"
            "\n"
        )

    def test_empty_description_is_placeholder(self, tmp_path):
        """An empty description is written as ``""``, INVALID until filled in."""
        readme = init_subgroup(tmp_path / "sg", h1="SG")
        content = readme.read_text(encoding="utf-8")
        assert '\ndescription: ""\n' in content
        doc = parse_subgroup(content)
        assert doc.metadata.description.is_invalid
        assert doc.metadata.blog_id.is_valid

    def test_raises_if_exists(self, tmp_path):
        init_subgroup(tmp_path / "sg", h1="SG")
        with pytest.raises(FileExistsError, match="already exists"):
            init_subgroup(tmp_path / "sg", h1="SG")


class TestInitBlog:
    def test_with_description(self, tmp_path):
        readme = init_blog(
            tmp_path / "01-my-blog",
            h1="My Blog",
            author="Alice",
            description="What this post covers.",
        )
        content = readme.read_text(encoding="utf-8")
        doc = parse_blog(content)
        today = date.today()
        assert doc.metadata.blog_id.is_valid
        assert doc.metadata.description.value == "What this post covers."
        assert doc.metadata.author.value == "Alice"
        assert doc.metadata.created_at.value == today
        assert doc.metadata.updated_at.value == today
        assert doc.prop.h1.value == "My Blog"
        assert doc.prop.body.is_missing
        assert emit_blog(doc) == content

    def test_exact_layout(self, tmp_path):
        readme = init_blog(tmp_path / "01-b", h1="B", author="UbdemoAuthor")
        content = readme.read_text(encoding="utf-8")
        blog_id = parse_blog(content).metadata.blog_id.value
        today = date.today().isoformat()
        assert content == (
            "---\n"
            f"blog_id: {blog_id}\n"
            'description: ""\n'
            'author: "UbdemoAuthor"\n'
            f'created_at: "{today}"\n'
            f'updated_at: "{today}"\n'
            "---\n"
            "\n"
            "# B\n"
        )

    def test_empty_description_is_placeholder(self, tmp_path):
        readme = init_blog(tmp_path / "01-b", h1="B", author="UbdemoAuthor")
        doc = parse_blog(readme.read_text(encoding="utf-8"))
        assert doc.metadata.description.is_invalid
        assert doc.metadata.author.is_valid

    def test_unique_blog_ids(self, tmp_path):
        ids = {
            parse_blog(
                init_blog(tmp_path / f"{i:02d}-b", h1="B", author="A").read_text(
                    encoding="utf-8"
                )
            ).metadata.blog_id.value
            for i in range(5)
        }
        assert len(ids) == 5

    def test_raises_if_exists(self, tmp_path):
        init_blog(tmp_path / "01-b", h1="B", author="UbdemoAuthor")
        with pytest.raises(FileExistsError, match="already exists"):
            init_blog(tmp_path / "01-b", h1="B", author="UbdemoAuthor")


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m62_init",
        preview=False,
    )

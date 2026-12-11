# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.init`` — Group / SubGroup / Blog 初始化.
"""

import pytest

from cookiecutter_pywf_unlisted_blog_demo.init import init_blog
from cookiecutter_pywf_unlisted_blog_demo.init import init_group
from cookiecutter_pywf_unlisted_blog_demo.init import init_subgroup
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_group
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup


_DOMAIN = "example.com"
_PREFIX = "blogs"


class TestInitGroup:
    def test_creates_readme(self, tmp_path):
        dir_path = tmp_path / "my-group"
        readme = init_group(dir_path, h1="My Group")
        assert readme.exists()
        content = readme.read_text(encoding="utf-8")
        assert "# My Group" in content

    def test_roundtrip_parse(self, tmp_path):
        dir_path = tmp_path / "my-group"
        readme = init_group(dir_path, h1="My Group")
        doc = parse_group(readme.read_text(encoding="utf-8"))
        assert doc.prop.h1.is_valid
        assert doc.prop.h1.value == "My Group"

    def test_creates_parent_dirs(self, tmp_path):
        dir_path = tmp_path / "deep" / "nested" / "group"
        readme = init_group(dir_path, h1="Group")
        assert readme.exists()

    def test_raises_if_exists(self, tmp_path):
        dir_path = tmp_path / "my-group"
        init_group(dir_path, h1="My Group")
        with pytest.raises(FileExistsError, match="already exists"):
            init_group(dir_path, h1="My Group")


class TestInitSubgroup:
    def test_creates_readme(self, tmp_path):
        dir_path = tmp_path / "my-subgroup"
        readme = init_subgroup(
            dir_path, h1="My SubGroup", domain=_DOMAIN, prefix=_PREFIX
        )
        assert readme.exists()

    def test_roundtrip_parse(self, tmp_path):
        dir_path = tmp_path / "my-subgroup"
        init_subgroup(dir_path, h1="My SubGroup", domain=_DOMAIN, prefix=_PREFIX)
        content = (dir_path / "README.md").read_text(encoding="utf-8")
        doc = parse_subgroup(content)
        assert doc.metadata.blog_id.is_valid
        assert doc.prop.h1.is_valid
        assert doc.prop.h1.value == "My SubGroup"
        assert doc.prop.update_at.is_valid
        assert doc.prop.link.is_valid
        assert _DOMAIN in doc.prop.link.value.url
        assert doc.prop.toc.is_valid
        assert doc.prop.toc.value == []

    def test_raises_if_exists(self, tmp_path):
        dir_path = tmp_path / "my-subgroup"
        init_subgroup(dir_path, h1="SG", domain=_DOMAIN, prefix=_PREFIX)
        with pytest.raises(FileExistsError):
            init_subgroup(dir_path, h1="SG", domain=_DOMAIN, prefix=_PREFIX)


class TestInitBlog:
    def test_creates_readme(self, tmp_path):
        dir_path = tmp_path / "01-my-blog"
        readme = init_blog(
            dir_path,
            h1="My Blog",
            domain=_DOMAIN,
            prefix=_PREFIX,
            author="UbdemoAuthor",
        )
        assert readme.exists()

    def test_roundtrip_parse(self, tmp_path):
        dir_path = tmp_path / "01-my-blog"
        init_blog(
            dir_path,
            h1="My Blog",
            domain=_DOMAIN,
            prefix=_PREFIX,
            author="UbdemoAuthor",
        )
        content = (dir_path / "README.md").read_text(encoding="utf-8")
        doc = parse_blog(content)
        assert doc.metadata.blog_id.is_valid
        assert doc.prop.h1.is_valid
        assert doc.prop.h1.value == "My Blog"
        assert doc.prop.author.is_valid
        assert doc.prop.author.value == "UbdemoAuthor"
        assert doc.prop.update_at.is_valid
        assert doc.prop.link.is_valid
        assert _DOMAIN in doc.prop.link.value.url

    def test_custom_author(self, tmp_path):
        dir_path = tmp_path / "01-blog"
        init_blog(dir_path, h1="Blog", domain=_DOMAIN, prefix=_PREFIX, author="Alice")
        content = (dir_path / "README.md").read_text(encoding="utf-8")
        doc = parse_blog(content)
        assert doc.prop.author.value == "Alice"

    def test_raises_if_exists(self, tmp_path):
        dir_path = tmp_path / "01-blog"
        init_blog(
            dir_path, h1="B", domain=_DOMAIN, prefix=_PREFIX, author="UbdemoAuthor"
        )
        with pytest.raises(FileExistsError):
            init_blog(
                dir_path, h1="B", domain=_DOMAIN, prefix=_PREFIX, author="UbdemoAuthor"
            )


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.init",
        preview=False,
    )

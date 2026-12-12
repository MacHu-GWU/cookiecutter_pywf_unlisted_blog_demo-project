# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m25_rewrite`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m25_rewrite import replace_blog_id
from cookiecutter_pywf_unlisted_blog_demo.m25_rewrite import replace_subgroup_toc

from cookiecutter_pywf_unlisted_blog_demo.m11_models import Link
from cookiecutter_pywf_unlisted_blog_demo.m11_models import PageKindEnum
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import new_blog_id
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.m23_parser import parse_subgroup
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_blog
from cookiecutter_pywf_unlisted_blog_demo.m62_init import init_subgroup


def test_replace_subgroup_toc(tmp_path):
    readme = init_subgroup(tmp_path / "sg", h1="Series", description="d")
    toc = [Link(title="Post A", url="https://d/p/AAAAAAAAAAAAAAAA/index.html")]
    out = replace_subgroup_toc(readme.read_text("utf-8"), toc)
    assert parse_subgroup(out).prop.toc.value == toc
    assert "## 文章目录\n\n- [Post A](https://d/p/AAAAAAAAAAAAAAAA/index.html)\n" in out


def test_replace_blog_id(tmp_path):
    readme = init_blog(tmp_path / "01-a", h1="A", author="X", description="d")
    new_id = new_blog_id()
    out = replace_blog_id(readme.read_text("utf-8"), PageKindEnum.blog, new_id)
    assert parse_blog(out).metadata.blog_id.value == new_id
    sg = init_subgroup(tmp_path / "sg", h1="S", description="d")
    out = replace_blog_id(sg.read_text("utf-8"), PageKindEnum.subgroup, new_id)
    assert parse_subgroup(out).metadata.blog_id.value == new_id


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m25_rewrite",
        preview=False,
    )

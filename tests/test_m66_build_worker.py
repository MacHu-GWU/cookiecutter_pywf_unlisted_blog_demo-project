# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m66_build_worker`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m66_build_worker import build_one_blog

from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_BASE_URL
from cookiecutter_pywf_unlisted_blog_demo.constants import LOCAL_LINK_MARKER
from cookiecutter_pywf_unlisted_blog_demo.m11_models import PageKindEnum
from cookiecutter_pywf_unlisted_blog_demo.m22_local_link import format_local_link_line
from cookiecutter_pywf_unlisted_blog_demo.m53_page import PageSpec


DIR_TEST_BLOGS = Path(__file__).parent / "data" / "blogs"

DOMAIN = "ubdemo-blogs.example.com"

PREFIX = "ubdemo-prefix/blogs"


def _make_spec(blog_id: str, description: str = "A description") -> PageSpec:
    base = f"https://{DOMAIN}/{PREFIX}/{blog_id}"
    return PageSpec(
        kind=PageKindEnum.blog,
        blog_id=blog_id,
        page_url=f"{base}/index.html",
        md_url=f"{base}/index.md",
        ai_reader_url=f"{AI_READER_BASE_URL}prompt",
        description=description,
        author="Alice",
        created_at="2025-03-10",
        updated_at="2025-03-11",
    )


# ============================================================================
# build_one_blog
# ============================================================================


class TestBuildOneBlog:
    def test_renders_index_html_and_index_md(self, tmp_path):
        md_path = (
            DIR_TEST_BLOGS / "valid-group/valid-subgroup/01-intro-to-html/README.md"
        )
        blog_id = "Tb4kRm7xNcWq2pYh"

        result = build_one_blog(md_path, _make_spec(blog_id), tmp_path)
        assert result.blog_id == blog_id
        assert result.md_path == md_path
        assert result.out_dir == tmp_path / blog_id

        content = (tmp_path / blog_id / "index.html").read_text(encoding="utf-8")
        assert "<html" in content.lower()
        assert "Introduction to HTML" in content
        # The generated header follows the H1, and <head> points at the raw md.
        assert content.index("</h1>") < content.index('class="ub-page-header"')
        assert '<link rel="alternate" type="text/markdown" href="index.md">' in content
        assert '<meta name="description" content="A description">' in content
        assert 'href="index.md"' in content

        # index.md is a byte-for-byte copy of the source README.md (this
        # fixture has no local link line).
        assert (tmp_path / blog_id / "index.md").read_bytes() == md_path.read_bytes()

    def test_local_link_line_is_not_published(self, tmp_path):
        md_path = tmp_path / "src" / "README.md"
        md_path.parent.mkdir()
        url = f"https://{DOMAIN}/{PREFIX}/Tb4kRm7xNcWq2pYh/index.html"
        source = (
            "---\nblog_id: Tb4kRm7xNcWq2pYh\n---\n\n# Title\n\n"
            + format_local_link_line(url)
            + "\n\nBody text.\n"
        )
        md_path.write_text(source, encoding="utf-8")
        build_one_blog(md_path, _make_spec("Tb4kRm7xNcWq2pYh"), tmp_path / "out")
        out = tmp_path / "out" / "Tb4kRm7xNcWq2pYh"
        assert (out / "index.md").read_text(encoding="utf-8") == (
            "---\nblog_id: Tb4kRm7xNcWq2pYh\n---\n\n# Title\n\nBody text.\n"
        )
        page_html = (out / "index.html").read_text(encoding="utf-8")
        assert LOCAL_LINK_MARKER not in page_html
        assert "🔗" not in page_html
        assert "Body text." in page_html

    def test_copies_assets_but_not_plain_html_or_other_md(self, tmp_path):
        """
        A ``-viz.html`` side page goes along; an ``.html`` without that suffix
        stays local (usually a local preview or a saved web page), and so does
        every ``.md`` other than the generated ``index.md``, such as a
        ``_plan.md`` planning note.
        """
        dir_src = tmp_path / "src"
        dir_src.mkdir()
        (dir_src / "README.md").write_text(
            "---\nblog_id: Tb4kRm7xNcWq2pYh\n---\n\n# T\n\nbody\n",
            encoding="utf-8",
        )
        (dir_src / "roadmap-viz.html").write_text("<p>roadmap</p>", encoding="utf-8")
        (dir_src / "scratch.html").write_text("<p>scratch</p>", encoding="utf-8")
        (dir_src / "diagram.svg").write_text("<svg/>", encoding="utf-8")
        (dir_src / "notes.txt").write_text("nope", encoding="utf-8")
        (dir_src / "_plan.md").write_text("# plan\n", encoding="utf-8")
        (dir_src / "draft.md").write_text("# draft\n", encoding="utf-8")
        (dir_src / "assets").mkdir()

        dir_out = tmp_path / "out"
        dir_out.mkdir()
        build_one_blog(dir_src / "README.md", _make_spec("Tb4kRm7xNcWq2pYh"), dir_out)

        dir_blog = dir_out / "Tb4kRm7xNcWq2pYh"
        assert sorted(p.name for p in dir_blog.iterdir()) == [
            "diagram.svg",
            "index.html",
            "index.md",
            "roadmap-viz.html",
        ]

        # The body is rendered by the builder; no source HTML replaced it.
        assert "<html" in (dir_blog / "index.html").read_text(encoding="utf-8").lower()


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m66_build_worker",
        preview=False,
    )

# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m56_llms_txt`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m56_llms_txt import default_dir_llms_txt
from cookiecutter_pywf_unlisted_blog_demo.m56_llms_txt import render_llms_txt
from cookiecutter_pywf_unlisted_blog_demo.m56_llms_txt import write_llms_txt

from cookiecutter_pywf_unlisted_blog_demo.constants import LLMS_FULL_TXT_FILENAME
from cookiecutter_pywf_unlisted_blog_demo.constants import LLMS_TXT_FILENAME
from cookiecutter_pywf_unlisted_blog_demo.paths import path_enum
from cookiecutter_pywf_unlisted_blog_demo.m31_scanner import list_blogs
import shutil
from pathlib import Path


DIR_TEST_BLOGS = path_enum.dir_unit_test / "data" / "blogs"

DOMAIN = "blogs.example.com"

PREFIX = "blogs"

SUBGROUP_LINES = [
    "- Mn3pQrSt98765432 Data Pipeline Design | Building robust data pipelines",
    "- XyZw9876Lmnp5432 Backend Systems | Backend architecture and design patterns",
    "- AbCdEfGh23456789 Web Development Fundamentals | Learn the basics of modern web development",
]

FULL_LINES = [
    SUBGROUP_LINES[0],
    "    - Qw5mTx8nRbYv3cKd ETL Basics | Extract, Transform, Load fundamentals",
    SUBGROUP_LINES[1],
    SUBGROUP_LINES[2],
    "    - Tb4kRm7xNcWq2pYh Introduction to HTML | Learn the basics of HTML markup",
    "    - Jf8sVn3dKwXe5gZt CSS Layouts | Modern CSS layout techniques",
]


def _subgroups(dir_blogs: Path):
    result = list_blogs(dir_blogs=dir_blogs, valid_only=False)
    return [(sg.subgroup, list(sg.blogs)) for g in result.groups for sg in g.subgroups]


def _entries(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.lstrip().startswith("- ")][2:]


def test_default_dir_llms_txt():
    assert default_dir_llms_txt(path_enum.dir_blogs) == (
        path_enum.dir_project_root / ".claude" / "skills" / "ulblog-search"
    )


class TestRenderLlmsTxt:
    def test_subgroups_only(self):
        text = render_llms_txt(_subgroups(DIR_TEST_BLOGS), DOMAIN, PREFIX, full=False)
        assert _entries(text) == SUBGROUP_LINES
        assert "llms-full.txt" in text

    def test_full(self):
        text = render_llms_txt(_subgroups(DIR_TEST_BLOGS), DOMAIN, PREFIX, full=True)
        assert _entries(text) == FULL_LINES

    def test_url_template_written_once(self):
        text = render_llms_txt(_subgroups(DIR_TEST_BLOGS), DOMAIN, PREFIX, full=True)
        assert f"https://{DOMAIN}/{PREFIX}/<blog_id>/index.md" in text
        assert f"https://{DOMAIN}/{PREFIX}/<blog_id>/index.html" in text
        # The entries carry only blog_ids, never a URL.
        assert text.count("https://") == 2

    def test_no_group_line(self):
        text = render_llms_txt(_subgroups(DIR_TEST_BLOGS), DOMAIN, PREFIX, full=True)
        for name in ("valid-group", "no-readme-group", "Valid Group"):
            assert name not in text

    def test_missing_description_and_multiline_values(self, tmp_path):
        sg = tmp_path / "blogs" / "g" / "sg"
        sg.mkdir(parents=True)
        (sg / "README.md").write_text(
            "---\nblog_id: Hq7RtYp3MxVb9KcW\n---\n\n# Series\n\n## 文章目录\n",
            encoding="utf-8",
        )
        blog = sg / "01-post"
        blog.mkdir()
        (blog / "README.md").write_text(
            "---\nblog_id: Zk2NpQr8LmWx4VtB\ndescription: |\n  two\n  lines\n---\n\n"
            "# Post\n\nBody.\n",
            encoding="utf-8",
        )
        text = render_llms_txt(_subgroups(tmp_path / "blogs"), DOMAIN, PREFIX, True)
        assert _entries(text) == [
            "- Hq7RtYp3MxVb9KcW Series",
            "    - Zk2NpQr8LmWx4VtB Post | two lines",
        ]


class TestWriteLlmsTxt:
    def test_dry_run_writes_nothing(self, tmp_path):
        out = tmp_path / "skill"
        changed = write_llms_txt(
            DOMAIN, PREFIX, dir_blogs=DIR_TEST_BLOGS, dir_out=out, real_run=False
        )
        assert changed == [out / LLMS_TXT_FILENAME, out / LLMS_FULL_TXT_FILENAME]
        assert not out.exists()

    def test_real_run_writes_then_is_idempotent(self, tmp_path):
        out = tmp_path / "skill"
        changed = write_llms_txt(DOMAIN, PREFIX, dir_blogs=DIR_TEST_BLOGS, dir_out=out)
        assert changed == [out / LLMS_TXT_FILENAME, out / LLMS_FULL_TXT_FILENAME]
        assert _entries((out / LLMS_TXT_FILENAME).read_text("utf-8")) == SUBGROUP_LINES
        full = (out / LLMS_FULL_TXT_FILENAME).read_text("utf-8")
        assert _entries(full) == FULL_LINES
        assert write_llms_txt(DOMAIN, PREFIX, DIR_TEST_BLOGS, out) == []

    def test_default_dir_out(self, tmp_path):
        dir_blogs = tmp_path / "blogs"
        shutil.copytree(DIR_TEST_BLOGS, dir_blogs)
        changed = write_llms_txt(DOMAIN, PREFIX, dir_blogs=dir_blogs)
        assert changed[0] == default_dir_llms_txt(dir_blogs) / LLMS_TXT_FILENAME
        assert changed[0].is_file()


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m56_llms_txt",
        preview=False,
    )

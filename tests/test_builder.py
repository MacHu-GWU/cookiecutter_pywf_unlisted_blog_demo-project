# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.builder`` — 博客构建管线.

使用 ``tests/data/blogs`` 下的固定测试数据, 产物写到 ``tmp_path``.

构建范围是 Blog **和** SubGroup 两个层级: SubGroup README 是系列索引页,
同样带 blog_id, 同样发布成 HTML. Group README 不参与构建.
"""

from cookiecutter_pywf_unlisted_blog_demo.builder import build_all_blogs
from cookiecutter_pywf_unlisted_blog_demo.builder import build_one_blog
from cookiecutter_pywf_unlisted_blog_demo.builder import is_copyable_asset

import pytest

import re
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.init import init_blog
from cookiecutter_pywf_unlisted_blog_demo.init import init_group
from cookiecutter_pywf_unlisted_blog_demo.init import init_subgroup
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup
from cookiecutter_pywf_unlisted_blog_demo.update_subgroup import update_all_subgroups
from cookiecutter_pywf_unlisted_blog_demo.utils import is_valid_blog_id

DIR_TEST_BLOGS = Path(__file__).parent / "data" / "blogs"

# 测试数据中已知的 VALID blog_id (见 tests/data/blogs/ 下的 README.md).
#
# builder 构建 Blog 和 SubGroup 两个层级 —— SubGroup README 是系列索引页,
# 同样有 blog_id, 同样要发布成 HTML. 两组分开列是为了让"少建了索引页"和
# "少建了博文"这两种回归各自报在自己那一行上.
VALID_BLOG_IDS = {
    "Tb4kRm7xNcWq2pYh",  # valid-group/valid-subgroup/01-intro-to-html
    "Jf8sVn3dKwXe5gZt",  # valid-group/valid-subgroup/02-css-layouts
    "Qw5mTx8nRbYv3cKd",  # no-readme-group/another-valid-subgroup/01-etl-basics
}

VALID_SUBGROUP_IDS = {
    "AbCdEfGh23456789",  # valid-group/valid-subgroup
    "XyZw9876Lmnp5432",  # valid-group/partial-subgroup
    "Mn3pQrSt98765432",  # no-readme-group/another-valid-subgroup
}

VALID_IDS = VALID_BLOG_IDS | VALID_SUBGROUP_IDS


# ============================================================================
# build_one_blog
# ============================================================================


class TestBuildOneBlog:
    def test_renders_index_html(self, tmp_path):
        md_path = (
            DIR_TEST_BLOGS / "valid-group/valid-subgroup/01-intro-to-html/README.md"
        )
        blog_id = "Tb4kRm7xNcWq2pYh"

        result = build_one_blog(md_path, blog_id, tmp_path)
        assert result.blog_id == blog_id
        assert result.out_dir == tmp_path / blog_id

        index_html = tmp_path / blog_id / "index.html"
        assert index_html.is_file()
        content = index_html.read_text(encoding="utf-8")
        assert "<html" in content.lower()
        assert "Introduction to HTML" in content

    def test_copies_viz_html_but_not_plain_html(self, tmp_path):
        """
        源目录里的 ``-viz.html`` 附页跟着搬走, 不带该后缀的 ``.html`` 留在本地.

        后者的典型来源是本地预览产物和浏览器另存的网页快照, 它们不该上线.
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

        dir_out = tmp_path / "out"
        dir_out.mkdir()
        build_one_blog(dir_src / "README.md", "Tb4kRm7xNcWq2pYh", dir_out)

        dir_blog = dir_out / "Tb4kRm7xNcWq2pYh"
        assert (dir_blog / "roadmap-viz.html").is_file()
        assert (dir_blog / "diagram.svg").is_file()
        assert (dir_blog / "scratch.html").exists() is False
        assert (dir_blog / "notes.txt").exists() is False

        # 正文是 builder 渲染的, 没有被源目录里的任何 HTML 顶掉.
        assert "<html" in (dir_blog / "index.html").read_text(encoding="utf-8").lower()


class TestIsCopyableAsset:
    @pytest.mark.parametrize(
        "name, expected",
        [
            ("cover.png", True),
            ("Cover.PNG", True),
            ("diagram.svg", True),
            ("example.py", True),
            ("roadmap-viz.html", True),
            ("ROADMAP-VIZ.HTML", True),
            ("scratch.html", False),
            ("index.html", False),
            ("viz.html", False),  # 后缀标记要求前面还有内容
            ("notes.txt", False),
            (".DS_Store", False),
        ],
    )
    def test_matrix(self, name, expected):
        assert is_copyable_asset(Path(name)) is expected


# ============================================================================
# build_all_blogs — dry-run
# ============================================================================


class TestDryRun:
    def test_dry_run_no_output_written(self, tmp_path):
        report = build_all_blogs(
            dir_blogs=DIR_TEST_BLOGS,
            dir_built=tmp_path / "out",
            real_run=False,
        )
        assert {b.blog_id for b in report.built} == VALID_IDS
        assert not (tmp_path / "out").exists()

    def test_dry_run_reports_skipped(self, tmp_path):
        report = build_all_blogs(
            dir_blogs=DIR_TEST_BLOGS,
            dir_built=tmp_path / "out",
            real_run=False,
        )
        assert len(report.skipped) > 0
        reasons = [s.reason for s in report.skipped]
        assert any("blog_id" in r for r in reasons)


# ============================================================================
# build_all_blogs — real-run
# ============================================================================


class TestRealRun:
    def test_real_run_creates_output(self, tmp_path):
        out = tmp_path / "out"
        report = build_all_blogs(
            dir_blogs=DIR_TEST_BLOGS,
            dir_built=out,
            workers=1,
            real_run=True,
        )
        assert {b.blog_id for b in report.built} == VALID_IDS
        for b in report.built:
            assert (b.out_dir / "index.html").is_file()

    def test_real_run_builds_subgroup_index_pages(self, tmp_path):
        """SubGroup README 是系列索引页, 和博文一样要渲染成 HTML."""
        out = tmp_path / "out"
        report = build_all_blogs(
            dir_blogs=DIR_TEST_BLOGS,
            dir_built=out,
            workers=1,
            real_run=True,
        )
        built_ids = {b.blog_id for b in report.built}
        assert VALID_SUBGROUP_IDS <= built_ids
        for blog_id in VALID_SUBGROUP_IDS:
            assert (out / blog_id / "index.html").is_file()

    def test_real_run_clears_stale_output(self, tmp_path):
        out = tmp_path / "out"
        stale = out / "stale-id"
        stale.mkdir(parents=True)
        (stale / "index.html").write_text("old", encoding="utf-8")

        build_all_blogs(
            dir_blogs=DIR_TEST_BLOGS,
            dir_built=out,
            workers=1,
            real_run=True,
        )
        assert not stale.exists()

    def test_real_run_multiprocess(self, tmp_path):
        out = tmp_path / "out"
        report = build_all_blogs(
            dir_blogs=DIR_TEST_BLOGS,
            dir_built=out,
            workers=2,
            real_run=True,
        )
        assert {b.blog_id for b in report.built} == VALID_IDS
        for b in report.built:
            assert (b.out_dir / "index.html").is_file()


# ============================================================================
# skip_invalid=False
# ============================================================================


class TestSkipInvalidFalse:
    def test_raises_on_invalid(self, tmp_path):
        with pytest.raises(ValueError, match="blog_id"):
            build_all_blogs(
                dir_blogs=DIR_TEST_BLOGS,
                dir_built=tmp_path / "out",
                skip_invalid=False,
                real_run=False,
            )


# ============================================================================
# Duplicate blog_id
# ============================================================================


class TestDuplicateBlogId:
    def test_duplicate_raises(self, tmp_path):
        """构造含重复 blog_id 的目录, 应 fail-fast."""
        dup_dir = tmp_path / "blogs" / "g" / "sg"
        dup_dir.mkdir(parents=True)
        # SubGroup README (scanner 需要它来识别 SubGroup)
        (dup_dir / "README.md").write_text(
            "---\nblog_id: SGxxxxxxxxxxxxxxx\n---\n\n# SG\n\n"
            "> - **更新时间**: 2026-05-16\n",
            encoding="utf-8",
        )
        for name in ("01-a", "02-b"):
            d = dup_dir / name
            d.mkdir(parents=True)
            (d / "README.md").write_text(
                "---\nblog_id: DUPDUPxyz2345678\n---\n\n"
                "# Title\n\n> - **主题**: x\n> - **作者**: UbdemoAuthor\n"
                "> - **更新时间**: 2026-05-16\n",
                encoding="utf-8",
            )

        with pytest.raises(ValueError, match="duplicate"):
            build_all_blogs(
                dir_blogs=tmp_path / "blogs",
                dir_built=tmp_path / "out",
                real_run=False,
            )


# ============================================================================
# Empty dir
# ============================================================================


class TestEmptyDir:
    def test_empty_dir(self, tmp_path):
        blogs = tmp_path / "blogs"
        blogs.mkdir()
        report = build_all_blogs(
            dir_blogs=blogs,
            dir_built=tmp_path / "out",
            real_run=False,
        )
        assert report.built == []
        assert report.skipped == []


# ============================================================================
# Core invariant: one link never leads to the others
# ============================================================================
#
# 这个模板的核心不变量: 单篇文章拿到链接就能打开, 但拿到一个链接不能找到其他
# 链接. 唯一的例外是 subgroup 合集页, 它按设计列出本 subgroup 的全部文章 (而且
# 只列本 subgroup 的). 下面的测试用和日常发布一样的流程 (init → update-subgroup
# → build) 造一棵 1 group / 2 subgroup / 每个 2 篇的树, 然后检查构建产物.
#
# 作者偶尔在正文里手写指向其他文章的链接是允许的 (写作规范只是建议不要这样做),
# 所以这里的文章正文都不含手写链接: 测试守住的是 "系统自己不生成任何跨页链接".

_DOMAIN = "ubdemo-blogs.example.com"
_PREFIX = "ubdemo-prefix/blogs"
_SERIES = {
    "series-alpha": ["01-alpha-one", "02-alpha-two"],
    "series-beta": ["01-beta-one", "02-beta-two"],
}
_PAGE_URL_RE = re.compile(
    re.escape(f"https://{_DOMAIN}/{_PREFIX}/") + r"([^/\s\"'<>)]+)/index\.html"
)


@pytest.fixture
def unlisted_site(tmp_path) -> dict:
    """造一棵 blog 树并完整构建, 返回 blog_id 映射和产物目录."""
    blogs = tmp_path / "blogs"
    init_group(blogs / "demo-group", h1="Demo Group")
    subgroup_ids: dict[str, str] = {}
    blog_ids: dict[str, dict[str, str]] = {}
    for sg_name, blog_names in _SERIES.items():
        sg_dir = blogs / "demo-group" / sg_name
        init_subgroup(sg_dir, h1=f"Series {sg_name}", domain=_DOMAIN, prefix=_PREFIX)
        subgroup_ids[sg_name] = parse_subgroup(
            (sg_dir / "README.md").read_text(encoding="utf-8")
        ).metadata.blog_id.value
        blog_ids[sg_name] = {}
        for blog_name in blog_names:
            blog_dir = sg_dir / blog_name
            readme = init_blog(
                blog_dir,
                h1=f"Post {blog_name}",
                domain=_DOMAIN,
                prefix=_PREFIX,
                author="UbdemoAuthor",
            )
            with readme.open("a", encoding="utf-8") as f:
                f.write("\n正文段落.\n\n![图](cover.svg)\n")
            (blog_dir / "cover.svg").write_text("<svg/>", encoding="utf-8")
            blog_ids[sg_name][blog_name] = parse_blog(
                readme.read_text(encoding="utf-8")
            ).metadata.blog_id.value
    update_all_subgroups(dir_blogs=blogs, real_run=True)
    dir_built = tmp_path / "out"
    build_all_blogs(dir_blogs=blogs, dir_built=dir_built, real_run=True, workers=1)
    return {
        "dir_built": dir_built,
        "subgroup_ids": subgroup_ids,
        "blog_ids": blog_ids,
    }


def _linked_page_ids(html: str) -> set[str]:
    return set(_PAGE_URL_RE.findall(html))


class TestUnlistedInvariant:
    def test_top_level_has_only_page_dirs(self, unlisted_site):
        """产物根目录下只有 ``<blog_id>/`` 目录: 没有首页, 归档页, sitemap, RSS, robots.txt."""
        dir_built = unlisted_site["dir_built"]
        expected = set(unlisted_site["subgroup_ids"].values())
        for ids in unlisted_site["blog_ids"].values():
            expected |= set(ids.values())
        entries = list(dir_built.iterdir())
        assert all(p.is_dir() for p in entries)
        assert {p.name for p in entries} == expected
        for name in [
            "index.html",
            "sitemap.xml",
            "rss.xml",
            "feed.xml",
            "atom.xml",
            "robots.txt",
        ]:
            assert not (dir_built / name).exists()
        all_files = [p.name for p in dir_built.rglob("*") if p.is_file()]
        assert not any(
            n.startswith("sitemap") or n.endswith((".xml", ".rss")) for n in all_files
        )

    def test_group_is_never_built(self, unlisted_site):
        """group 不是页面: 产物里没有任何文件提到 group 名."""
        for p in unlisted_site["dir_built"].rglob("*.html"):
            assert "Demo Group" not in p.read_text(encoding="utf-8")

    def test_blog_page_links_only_to_itself(self, unlisted_site):
        """blog 页里唯一指向站内页面的链接是它自己的 ``本文链接``, 不链接 subgroup 或其他 blog."""
        dir_built = unlisted_site["dir_built"]
        for ids in unlisted_site["blog_ids"].values():
            for blog_id in ids.values():
                html = (dir_built / blog_id / "index.html").read_text(encoding="utf-8")
                assert _linked_page_ids(html) == {blog_id}

    def test_subgroup_page_links_only_its_own_blogs(self, unlisted_site):
        """subgroup 合集页列出本 subgroup 的全部文章, 不列其他 subgroup 的文章."""
        dir_built = unlisted_site["dir_built"]
        for sg_name, sg_id in unlisted_site["subgroup_ids"].items():
            html = (dir_built / sg_id / "index.html").read_text(encoding="utf-8")
            own_blogs = set(unlisted_site["blog_ids"][sg_name].values())
            assert _linked_page_ids(html) == own_blogs | {sg_id}

    def test_every_page_is_noindex(self, unlisted_site):
        """每个构建出来的页面都带 noindex 和 no-referrer."""
        pages = list(unlisted_site["dir_built"].glob("*/index.html"))
        assert len(pages) == 6
        for p in pages:
            html = p.read_text(encoding="utf-8")
            assert '<meta name="robots" content="noindex,nofollow">' in html
            assert '<meta name="referrer" content="no-referrer">' in html

    def test_page_dir_names_are_unguessable(self, unlisted_site):
        """页面目录名就是 blog_id: 合法的随机 ID, 不含序号, 标题 slug 或 group / subgroup 名."""
        names = [p.name for p in unlisted_site["dir_built"].iterdir()]
        for name in names:
            assert is_valid_blog_id(name)
            for word in ["demo-group", "series", "alpha", "beta", "01", "02"]:
                assert word not in name.lower()


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.builder",
        preview=False,
    )

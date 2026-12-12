# -*- coding: utf-8 -*-

"""
Unit tests for ``cookiecutter_pywf_unlisted_blog_demo.builder``, the blog build
pipeline.

Most tests build the fixed data under ``tests/data/blogs`` and write the output
to ``tmp_path``.

Both the Blog and the SubGroup level are built: a SubGroup README is the series
index page, has a blog_id too, and is published as HTML. Group READMEs are
never built.
"""

from cookiecutter_pywf_unlisted_blog_demo.builder import BuildReport
from cookiecutter_pywf_unlisted_blog_demo.builder import build_all_blogs
from cookiecutter_pywf_unlisted_blog_demo.builder import build_one_blog

import pytest

import html
import re
import shutil
from pathlib import Path
from urllib.parse import unquote

from cookiecutter_pywf_unlisted_blog_demo.build_manifest import hash_file
from cookiecutter_pywf_unlisted_blog_demo.build_manifest import hash_search_slug
from cookiecutter_pywf_unlisted_blog_demo.build_manifest import manifest_path
from cookiecutter_pywf_unlisted_blog_demo.build_manifest import read_build_manifest
from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_BASE_URL
from cookiecutter_pywf_unlisted_blog_demo.constants import LOCAL_LINK_MARKER
from cookiecutter_pywf_unlisted_blog_demo.constants import MERMAID_VENDOR_PATH
from cookiecutter_pywf_unlisted_blog_demo.constants import VENDOR_DIRNAME
from cookiecutter_pywf_unlisted_blog_demo.init import init_blog
from cookiecutter_pywf_unlisted_blog_demo.init import init_group
from cookiecutter_pywf_unlisted_blog_demo.init import init_subgroup
from cookiecutter_pywf_unlisted_blog_demo.local_link import format_local_link_line
from cookiecutter_pywf_unlisted_blog_demo.local_link import strip_local_link
from cookiecutter_pywf_unlisted_blog_demo.page import PageKindEnum
from cookiecutter_pywf_unlisted_blog_demo.page import PageSpec
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup
from cookiecutter_pywf_unlisted_blog_demo.paths import path_enum
from cookiecutter_pywf_unlisted_blog_demo.search_page import SEARCH_SLUG_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.update_subgroup import update_all_subgroups
from cookiecutter_pywf_unlisted_blog_demo.utils import is_valid_blog_id
from cookiecutter_pywf_unlisted_blog_demo.utils import new_blog_id

DIR_TEST_BLOGS = Path(__file__).parent / "data" / "blogs"

DOMAIN = "ubdemo-blogs.example.com"
PREFIX = "ubdemo-prefix/blogs"
_PACKAGED_MERMAID_JS = path_enum.dir_package / "static" / "mermaid.min.js"

# Known VALID blog_ids in the test data (see the README.md files under
# tests/data/blogs/).
#
# Blog and SubGroup pages are listed apart, so that "an index page was not
# built" and "a post was not built" each fail on their own line.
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


def _copy_test_blogs(tmp_path: Path) -> Path:
    """
    A private copy of the fixture tree: a real build writes the ``url`` line
    into each source README, and must never touch ``tests/data``.
    """
    dst = tmp_path / "src-blogs"
    if not dst.exists():
        shutil.copytree(DIR_TEST_BLOGS, dst)
    return dst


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


_TOC_HEADING = "## 文章目录"


def _assert_raw_md_is_source(report: BuildReport) -> None:
    """
    ``index.md`` is the source README minus its local link line; on a subgroup
    only the 文章目录 section may differ, since the build renders it.
    """
    for b in report.built:
        source = strip_local_link(b.md_path.read_text(encoding="utf-8"))
        published = (b.out_dir / "index.md").read_text(encoding="utf-8")
        assert LOCAL_LINK_MARKER not in published
        if _TOC_HEADING in published:
            head = published.split(_TOC_HEADING)[0].rstrip()
            assert head == source.split(_TOC_HEADING)[0].rstrip()
        else:
            assert published == source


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


# ============================================================================
# build_all_blogs: dry-run
# ============================================================================


class TestDryRun:
    def test_dry_run_defaults_to_repo_paths(self):
        """Without paths, the repo's ``blogs/`` is scanned; dry-run writes nothing."""
        report = build_all_blogs(domain=DOMAIN, prefix=PREFIX)
        assert report.built
        for b in report.built:
            assert b.md_path.is_relative_to(path_enum.dir_blogs)
            assert b.out_dir == path_enum.dir_tmp_blogs / b.blog_id

    def test_dry_run_no_output_written(self, tmp_path):
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=_copy_test_blogs(tmp_path),
            dir_built=tmp_path / "out",
            real_run=False,
        )
        assert {b.blog_id for b in report.built} == VALID_IDS
        assert not (tmp_path / "out").exists()

    def test_dry_run_reports_skipped(self, tmp_path):
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=_copy_test_blogs(tmp_path),
            dir_built=tmp_path / "out",
            real_run=False,
        )
        assert len(report.skipped) > 0
        reasons = [s.reason for s in report.skipped]
        assert any("invalid blog_id" in r for r in reasons)


# ============================================================================
# build_all_blogs: real-run
# ============================================================================


class TestRealRun:
    def test_real_run_creates_output(self, tmp_path):
        out = tmp_path / "out"
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=_copy_test_blogs(tmp_path),
            dir_built=out,
            workers=1,
            real_run=True,
            verbose=True,
        )
        assert {b.blog_id for b in report.built} == VALID_IDS
        for b in report.built:
            assert (b.out_dir / "index.html").is_file()
        _assert_raw_md_is_source(report)

    def test_real_run_writes_local_link_into_sources(self, tmp_path):
        """
        Every built page's source README gets its own link right below the H1,
        before rendering; neither ``index.html`` nor ``index.md`` carries it.
        A second build changes nothing.
        """
        src = _copy_test_blogs(tmp_path)
        kwargs = dict(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=src,
            dir_built=tmp_path / "out",
            workers=1,
            real_run=True,
        )
        report = build_all_blogs(**kwargs)
        assert sorted(report.link_updated) == sorted(b.md_path for b in report.built)
        for b in report.built:
            text = b.md_path.read_text(encoding="utf-8")
            url = f"https://{DOMAIN}/{PREFIX}/{b.blog_id}/index.html"
            assert f"\n\n{format_local_link_line(url)}\n" in text
            assert LOCAL_LINK_MARKER not in (b.out_dir / "index.html").read_text(
                encoding="utf-8"
            )
        _assert_raw_md_is_source(report)
        # Skipped pages (no valid blog_id) are not touched.
        for skipped in report.skipped:
            if skipped.md_path.is_file():
                text = skipped.md_path.read_text(encoding="utf-8")
                assert LOCAL_LINK_MARKER not in text
        second = build_all_blogs(**kwargs)
        assert second.link_updated == []
        assert second.llms_txt_updated == []

    def test_dry_run_lists_link_updates_without_writing(self, tmp_path):
        src = _copy_test_blogs(tmp_path)
        before = {p: p.read_bytes() for p in src.rglob("README.md")}
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=src,
            dir_built=tmp_path / "out",
            real_run=False,
        )
        assert sorted(report.link_updated) == sorted(b.md_path for b in report.built)
        assert {p: p.read_bytes() for p in src.rglob("README.md")} == before
        assert len(report.llms_txt_updated) == 2
        assert not any(p.exists() for p in report.llms_txt_updated)

    def test_real_run_writes_llms_txt_outside_the_build_output(self, tmp_path):
        """llms.txt lists every page, so it goes to the skill folder, never to R2."""
        src = _copy_test_blogs(tmp_path)
        out = tmp_path / "out"
        skill = tmp_path / "skill"
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=src,
            dir_built=out,
            workers=1,
            real_run=True,
            dir_llms_txt=skill,
        )
        assert report.llms_txt_updated == [
            skill / "llms.txt",
            skill / "llms-full.txt",
        ]
        full = (skill / "llms-full.txt").read_text(encoding="utf-8")
        for b in report.built:
            assert f"- {b.blog_id} " in full
        assert not list(out.rglob("llms*.txt"))

    def test_real_run_builds_subgroup_index_pages(self, tmp_path):
        """A SubGroup README is the series index page, rendered like a post."""
        out = tmp_path / "out"
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=_copy_test_blogs(tmp_path),
            dir_built=out,
            workers=1,
            real_run=True,
        )
        built_ids = {b.blog_id for b in report.built}
        assert VALID_SUBGROUP_IDS <= built_ids
        for blog_id in VALID_SUBGROUP_IDS:
            assert (out / blog_id / "index.html").is_file()
            assert (out / blog_id / "index.md").is_file()

    def test_real_run_clears_stale_output(self, tmp_path):
        out = tmp_path / "out"
        stale = out / "stale-id"
        stale.mkdir(parents=True)
        (stale / "index.html").write_text("old", encoding="utf-8")

        build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=_copy_test_blogs(tmp_path),
            dir_built=out,
            workers=1,
            real_run=True,
        )
        assert not stale.exists()

    @pytest.mark.parametrize("workers", [2, None])
    def test_real_run_multiprocess(self, tmp_path, workers):
        """``workers=None`` uses ``os.cpu_count()`` processes."""
        out = tmp_path / "out"
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=_copy_test_blogs(tmp_path),
            dir_built=out,
            workers=workers,
            real_run=True,
        )
        assert {b.blog_id for b in report.built} == VALID_IDS
        for b in report.built:
            assert (b.out_dir / "index.html").is_file()
        _assert_raw_md_is_source(report)


# ============================================================================
# skip_invalid=False and skip reasons
# ============================================================================


class TestSkipInvalidFalse:
    def test_raises_on_invalid(self, tmp_path):
        with pytest.raises(ValueError, match="blog_id"):
            build_all_blogs(
                domain=DOMAIN,
                prefix=PREFIX,
                dir_blogs=_copy_test_blogs(tmp_path),
                dir_built=tmp_path / "out",
                skip_invalid=False,
                real_run=False,
            )


class TestMissingBlogId:
    def test_missing_blog_id_is_skipped_with_repair_hint(self, tmp_path):
        """A page without ``blog_id`` is skipped and the reason names the fix."""
        sg = tmp_path / "blogs" / "g" / "sg"
        sg.mkdir(parents=True)
        (sg / "README.md").write_text("# SG\n", encoding="utf-8")

        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=tmp_path / "blogs",
            dir_built=tmp_path / "out",
            real_run=True,
        )
        assert report.built == []
        assert [s.md_path for s in report.skipped] == [sg / "README.md"]
        assert "repair-blog-ids" in report.skipped[0].reason


# ============================================================================
# Duplicate blog_id
# ============================================================================


class TestDuplicateBlogId:
    def test_duplicate_raises(self, tmp_path):
        """A duplicate blog_id fails fast."""
        dup_dir = tmp_path / "blogs" / "g" / "sg"
        dup_dir.mkdir(parents=True)
        # SubGroup README (the scanner needs it to recognize the SubGroup)
        (dup_dir / "README.md").write_text(
            "---\nblog_id: SGxxxxxxxxxxxxxx\n---\n\n# SG\n",
            encoding="utf-8",
        )
        for name in ("01-a", "02-b"):
            d = dup_dir / name
            d.mkdir(parents=True)
            (d / "README.md").write_text(
                "---\nblog_id: DUPDUPxyz2345678\nauthor: UbdemoAuthor\n---\n\n"
                "# Title\n",
                encoding="utf-8",
            )

        with pytest.raises(ValueError, match="duplicate"):
            build_all_blogs(
                domain=DOMAIN,
                prefix=PREFIX,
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
            domain=DOMAIN,
            prefix=PREFIX,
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
# The core invariant of this template: a single post opens from its own link,
# but one link never leads to the others. The one exception is the subgroup
# index page, which by design lists every post of its own subgroup (and only
# those). The fixture builds a tree of 1 group / 2 subgroups / 2 posts each
# with the same flow as a normal publish (init -> update-subgroup -> build),
# then the tests check the build output.
#
# Authors may occasionally hand-write a link to another post in a body (the
# writing standard only advises against it), so the bodies here hold no
# hand-written links: the tests guard that the system itself never generates a
# cross-page link.

_SERIES = {
    "series-alpha": ["01-alpha-one", "02-alpha-two"],
    "series-beta": ["01-beta-one", "02-beta-two"],
}
# Any reference to a published page or its raw markdown, absolute.
_PAGE_REF_RE = re.compile(
    re.escape(f"https://{DOMAIN}/{PREFIX}/")
    + r"([^/\s\"'<>()\[\]]+)/index\.(?:html|md)"
)
_AI_READER_HREF_RE = re.compile(r'<li class="ub-ai-reader">.*?<a href="([^"]+)"')
# The value of the ``Copy share text`` button.
_SHARE_TEXT_RE = re.compile(r'data-copy="([^"]*)"[^>]*>Copy share text<')
# A ``.md`` planning note next to a post; it must never reach the output.
_PLAN_MD = "_plan.md"


class TestDraftsAndBuildTimeToc:
    """Drafts stay local; the published 文章目录 always equals the AI reader list."""

    def _site(self, tmp_path):
        blogs = tmp_path / "blogs"
        init_group(blogs / "g", h1="G")
        sg_dir = blogs / "g" / "sg"
        init_subgroup(sg_dir, h1="Series", description="d")
        readmes = {}
        for name in ("01-pub", "02-draft"):
            readmes[name] = init_blog(
                sg_dir / name, h1=f"Post {name}", author="A", description="d"
            )
        text = readmes["02-draft"].read_text(encoding="utf-8")
        readmes["02-draft"].write_text(
            text.replace("\n---\n", "\ndraft: true\n---\n", 1), encoding="utf-8"
        )
        update_all_subgroups(
            domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs, real_run=True
        )
        # Added after update-subgroup: the README's 文章目录 is now stale.
        readmes["03-late"] = init_blog(
            sg_dir / "03-late", h1="Post 03-late", author="A", description="d"
        )
        ids = {
            name: parse_blog(p.read_text(encoding="utf-8")).metadata.blog_id.value
            for name, p in readmes.items()
        }
        sg_readme = sg_dir / "README.md"
        sg_id = parse_subgroup(sg_readme.read_text("utf-8")).metadata.blog_id.value
        out = tmp_path / "out"
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=blogs,
            dir_built=out,
            workers=1,
            real_run=True,
        )
        return report, readmes, ids, sg_id, sg_readme, out, tmp_path

    def test_draft_is_not_built(self, tmp_path):
        report, readmes, ids, *_ = self._site(tmp_path)
        assert report.drafts == [readmes["02-draft"]]
        assert ids["02-draft"] not in {b.blog_id for b in report.built}
        assert LOCAL_LINK_MARKER not in readmes["02-draft"].read_text("utf-8")

    def test_published_toc_matches_ai_reader(self, tmp_path):
        report, _, ids, sg_id, sg_readme, out, _ = self._site(tmp_path)
        # The README still lists only 01 (update-subgroup ran before 03 existed).
        assert ids["03-late"] not in sg_readme.read_text("utf-8")
        page_html = (out / sg_id / "index.html").read_text("utf-8")
        page_md = (out / sg_id / "index.md").read_text("utf-8")
        expected = {ids["01-pub"], ids["03-late"]}
        toc_md = page_md.split("## 文章目录")[1]
        assert set(_PAGE_REF_RE.findall(toc_md)) == expected
        assert set(_PAGE_REF_RE.findall(_ai_reader_prompt(page_html))) == expected
        assert ids["02-draft"] not in page_html
        assert ids["02-draft"] not in page_md

    def test_no_vendor_dir_without_a_diagram(self, tmp_path):
        """No page draws a diagram, so the output root holds page dirs only."""
        report, *_, out, _ = self._site(tmp_path)
        assert report.built
        assert not (out / VENDOR_DIRNAME).exists()

    def test_search_page(self, tmp_path):
        """
        With a slug, the build writes ``<slug>/index.html`` listing every
        published page (no draft) and records the slug's hash.
        """
        slug = new_blog_id(length=SEARCH_SLUG_LENGTH)
        blogs = tmp_path / "blogs"
        self._site(tmp_path)  # builds once without a slug
        out = tmp_path / "out-search"
        report = build_all_blogs(
            domain=DOMAIN,
            prefix=PREFIX,
            dir_blogs=blogs,
            dir_built=out,
            workers=1,
            real_run=True,
            search_slug=slug,
            github_repo_url="https://github.com/o/r",
        )
        page = (out / slug / "index.html").read_text("utf-8")
        ids = {b.blog_id for b in report.built}
        assert report.search_entries == len(ids) == 3  # subgroup, 01, 03
        assert _referenced_page_ids(page) == ids
        assert read_build_manifest(out).search_slug_sha256 == hash_search_slug(slug)
        # The output root: page dirs plus the search dir, nothing else.
        assert {p.name for p in out.iterdir()} == ids | {slug}

    def test_manifest_records_every_written_file_with_its_md5(self, tmp_path):
        """
        The workers hash what they write: the manifest lists exactly the
        files in the output, each with the right MD5, in source order.
        """
        slug = new_blog_id(length=SEARCH_SLUG_LENGTH)
        blogs = tmp_path / "blogs"
        self._site(tmp_path)
        results = {}
        for workers in (1, 3):
            out = tmp_path / f"out-{workers}"
            build_all_blogs(
                domain=DOMAIN,
                prefix=PREFIX,
                dir_blogs=blogs,
                dir_built=out,
                workers=workers,
                real_run=True,
                search_slug=slug,
            )
            objects = read_build_manifest(out).objects
            on_disk = sorted(
                p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()
            )
            assert sorted(o.key for o in objects) == on_disk
            for o in objects:
                assert (o.md5, o.size) == hash_file(out / o.key)
            pages = [o for o in objects if o.source]
            assert [o.source for o in pages] == sorted(o.source for o in pages)
            assert all(o.source.startswith("blogs/g/sg") for o in pages)
            assert all(o.key.startswith(o.blog_id + "/") for o in pages)
            assert [o.key for o in objects if not o.source] == [f"{slug}/index.html"]
            results[workers] = objects
        assert results[1] == results[3]

    def test_bad_search_slug_fails_before_any_write(self, tmp_path):
        out = tmp_path / "out"
        (out / "keep").mkdir(parents=True)
        with pytest.raises(ValueError, match="ULBLOG_SEARCH_SLUG"):
            build_all_blogs(
                domain=DOMAIN,
                prefix=PREFIX,
                dir_blogs=tmp_path / "blogs",
                dir_built=out,
                real_run=True,
                search_slug="too-short",
            )
        assert (out / "keep").is_dir()

    def test_draft_not_in_llms_txt_and_manifest_written(self, tmp_path):
        _, readmes, ids, _, _, out, root = self._site(tmp_path)
        full = (root / ".claude/skills/ulblog-search/llms-full.txt").read_text("utf-8")
        assert ids["01-pub"] in full
        assert ids["02-draft"] not in full
        manifest = read_build_manifest(out)
        assert manifest.domain == DOMAIN
        assert manifest.drafts == [str(readmes["02-draft"])]
        assert manifest_path(out).is_file()
        assert manifest_path(out).parent == out.parent


@pytest.fixture
def unlisted_site(tmp_path) -> dict:
    """Build a blog tree end to end; return the blog_id maps and the output dir."""
    blogs = tmp_path / "blogs"
    init_group(blogs / "demo-group", h1="Demo Group")
    subgroup_ids: dict[str, str] = {}
    blog_ids: dict[str, dict[str, str]] = {}
    sources: dict[str, Path] = {}
    for sg_name, blog_names in _SERIES.items():
        sg_dir = blogs / "demo-group" / sg_name
        init_subgroup(
            sg_dir,
            h1=f"Series {sg_name}",
            description=f"What {sg_name} covers.",
        )
        (sg_dir / _PLAN_MD).write_text("# Series plan\n", encoding="utf-8")
        blog_ids[sg_name] = {}
        for blog_name in blog_names:
            blog_dir = sg_dir / blog_name
            readme = init_blog(
                blog_dir,
                h1=f"Post {blog_name}",
                author="UbdemoAuthor",
                description=f"What {blog_name} covers.",
            )
            with readme.open("a", encoding="utf-8") as f:
                f.write(
                    "\nBody paragraph.\n\n![figure](cover.svg)\n\n"
                    "```mermaid\ngraph TD\n  A --> B\n```\n"
                )
            (blog_dir / "cover.svg").write_text("<svg/>", encoding="utf-8")
            blog_id = parse_blog(
                readme.read_text(encoding="utf-8")
            ).metadata.blog_id.value
            blog_ids[sg_name][blog_name] = blog_id
            sources[blog_id] = readme
        # A planning note next to one post, as ulblog-plan / ulblog-write leave.
        (sg_dir / blog_names[0] / _PLAN_MD).write_text(
            "# Plan\n\n- next: write the second post\n", encoding="utf-8"
        )
    update_all_subgroups(domain=DOMAIN, prefix=PREFIX, dir_blogs=blogs, real_run=True)
    for sg_name in _SERIES:
        sg_readme = blogs / "demo-group" / sg_name / "README.md"
        sg_id = parse_subgroup(
            sg_readme.read_text(encoding="utf-8")
        ).metadata.blog_id.value
        subgroup_ids[sg_name] = sg_id
        sources[sg_id] = sg_readme
    dir_built = tmp_path / "out"
    build_all_blogs(
        domain=DOMAIN,
        prefix=PREFIX,
        dir_blogs=blogs,
        dir_built=dir_built,
        real_run=True,
        workers=1,
    )
    return {
        "dir_built": dir_built,
        "subgroup_ids": subgroup_ids,
        "blog_ids": blog_ids,
        "sources": sources,
    }


def _decode(text: str) -> str:
    """HTML-unescape, then URL-decode, so the AI reader deeplink prompt is visible."""
    return unquote(html.unescape(text))


def _referenced_page_ids(text: str) -> set[str]:
    return set(_PAGE_REF_RE.findall(_decode(text)))


def _ai_reader_prompt(page_html: str) -> str:
    match = _AI_READER_HREF_RE.search(page_html)
    assert match is not None
    href = html.unescape(match.group(1))
    assert href.startswith(AI_READER_BASE_URL)
    return unquote(href[len(AI_READER_BASE_URL) :])


def _all_page_ids(site: dict) -> set[str]:
    ids = set(site["subgroup_ids"].values())
    for blog_map in site["blog_ids"].values():
        ids |= set(blog_map.values())
    return ids


class TestUnlistedInvariant:
    def test_top_level_has_only_page_dirs(self, unlisted_site):
        """
        The output root holds only ``<blog_id>/`` dirs, plus ``_vendor/`` with
        exactly the packaged mermaid.js (nothing about any post): no home
        page, archive, sitemap, feed, robots.txt.
        """
        dir_built = unlisted_site["dir_built"]
        all_entries = list(dir_built.iterdir())
        assert all(p.is_dir() for p in all_entries)
        assert {p.name for p in all_entries} == _all_page_ids(unlisted_site) | {
            VENDOR_DIRNAME
        }
        vendor_files = [
            p for p in (dir_built / VENDOR_DIRNAME).rglob("*") if p.is_file()
        ]
        assert vendor_files == [dir_built / MERMAID_VENDOR_PATH]
        assert vendor_files[0].read_bytes() == _PACKAGED_MERMAID_JS.read_bytes()
        entries = [p for p in all_entries if p.name != VENDOR_DIRNAME]
        for name in [
            "index.html",
            "index.md",
            "sitemap.xml",
            "rss.xml",
            "feed.xml",
            "atom.xml",
            "robots.txt",
        ]:
            assert not (dir_built / name).exists()
        all_files = [p.name.lower() for p in dir_built.rglob("*") if p.is_file()]
        assert not any(
            n.startswith(("sitemap", "rss", "atom", "feed", "robots"))
            or n.endswith((".xml", ".rss", ".txt"))
            for n in all_files
        )
        # Page dirs are flat: no nested directory anywhere.
        assert all(p.is_file() for d in entries for p in d.iterdir())

    def test_group_is_never_built(self, unlisted_site):
        """A group is not a page: no output file mentions the group name."""
        for p in unlisted_site["dir_built"].rglob("*"):
            if p.suffix in (".html", ".md"):
                text = p.read_text(encoding="utf-8")
                assert "Demo Group" not in text
                assert "demo-group" not in text

    def test_blog_page_links_only_to_itself(self, unlisted_site):
        """
        A blog page, and its published raw markdown, reference no page but its
        own: not in a link, a copy button, nor inside the AI reader prompt.
        """
        dir_built = unlisted_site["dir_built"]
        for blog_map in unlisted_site["blog_ids"].values():
            for blog_id in blog_map.values():
                page_html = (dir_built / blog_id / "index.html").read_text(
                    encoding="utf-8"
                )
                assert _referenced_page_ids(page_html) == {blog_id}
                raw_md = (dir_built / blog_id / "index.md").read_text(encoding="utf-8")
                # No other page, and no local link line.
                assert _referenced_page_ids(raw_md) <= {blog_id}
                assert LOCAL_LINK_MARKER not in raw_md

                # The AI reader prompt names exactly this post's index.md.
                prompt = _ai_reader_prompt(page_html)
                own_md_url = f"https://{DOMAIN}/{PREFIX}/{blog_id}/index.md"
                assert _PAGE_REF_RE.findall(prompt) == [blog_id]
                assert own_md_url in prompt

                # Relative links stay inside the page's own directory; the
                # one exception is the shared mermaid.js.
                for ref in re.findall(r'(?:href|src)="([^"]+)"', page_html):
                    if ref.startswith(("https://", "http://", "#", "data:")):
                        continue
                    if ref == f"../{MERMAID_VENDOR_PATH}":
                        continue
                    assert "/" not in ref and ".." not in ref, ref
                assert f'src="../{MERMAID_VENDOR_PATH}"' in page_html

    def test_subgroup_page_links_only_its_own_blogs(self, unlisted_site):
        """
        A subgroup index page references every post of its own subgroup plus
        itself, and nothing else; its AI reader prompt lists exactly the same
        posts as its 文章目录, in the same order.
        """
        dir_built = unlisted_site["dir_built"]
        for sg_name, sg_id in unlisted_site["subgroup_ids"].items():
            page_html = (dir_built / sg_id / "index.html").read_text(encoding="utf-8")
            own_blogs = set(unlisted_site["blog_ids"][sg_name].values())
            assert _referenced_page_ids(page_html) == own_blogs | {sg_id}
            raw_md = (dir_built / sg_id / "index.md").read_text(encoding="utf-8")
            # Its own blogs (文章目录), nothing else; no local link line.
            assert _referenced_page_ids(raw_md) == own_blogs
            assert LOCAL_LINK_MARKER not in raw_md

            toc_ids = [
                _PAGE_REF_RE.search(link.url).group(1)
                for link in parse_subgroup(raw_md).prop.toc.value
            ]
            prompt_ids = _PAGE_REF_RE.findall(_ai_reader_prompt(page_html))
            assert prompt_ids == toc_ids
            assert set(toc_ids) == own_blogs
            # The prompt points at the raw markdown, never the HTML page.
            assert "/index.html" not in _ai_reader_prompt(page_html)

    def test_every_page_is_noindex(self, unlisted_site):
        """Every built page carries noindex,nofollow and no-referrer."""
        pages = list(unlisted_site["dir_built"].glob("*/index.html"))
        assert len(pages) == 6
        for p in pages:
            page_html = p.read_text(encoding="utf-8")
            assert '<meta name="robots" content="noindex,nofollow">' in page_html
            assert '<meta name="referrer" content="no-referrer">' in page_html

    def test_page_dir_names_are_unguessable(self, unlisted_site):
        """
        A page dir name is its blog_id: a valid random ID, with no sequence,
        slug, or group / subgroup name. ``_vendor`` can never be a blog_id
        (``_`` is not in the charset), so it cannot shadow a page.
        """
        assert not is_valid_blog_id(VENDOR_DIRNAME)
        names = [p.name for p in unlisted_site["dir_built"].iterdir()]
        names.remove(VENDOR_DIRNAME)
        for name in names:
            assert is_valid_blog_id(name)
            for word in ["demo-group", "series", "alpha", "beta", "01", "02"]:
                assert word not in name.lower()

    def test_raw_md_is_source_and_plan_md_stays_local(self, unlisted_site):
        """
        Every page dir has ``index.md``, its source README.md minus the local
        link line that the build wrote into the source, and it is the only ``.md`` in the output: the ``_plan.md`` next to a
        post and next to each subgroup README never leaves the machine.
        """
        dir_built = unlisted_site["dir_built"]
        sources = unlisted_site["sources"]
        assert set(sources) == _all_page_ids(unlisted_site)
        # The planning notes really sit next to the sources.
        for sg_name, blog_names in _SERIES.items():
            sg_id = unlisted_site["subgroup_ids"][sg_name]
            first_blog_id = unlisted_site["blog_ids"][sg_name][blog_names[0]]
            assert (sources[sg_id].parent / _PLAN_MD).is_file()
            assert (sources[first_blog_id].parent / _PLAN_MD).is_file()
        for blog_id, source in sources.items():
            text = source.read_text(encoding="utf-8")
            assert LOCAL_LINK_MARKER in text
            published = (dir_built / blog_id / "index.md").read_text(encoding="utf-8")
            assert published == strip_local_link(text)
        md_files = [p for p in dir_built.rglob("*") if p.suffix.lower() == ".md"]
        assert len(md_files) == len(sources)
        assert all(p.name == "index.md" for p in md_files)
        # Nothing named like a planning note; ``_vendor/`` is the one
        # underscore name, and it holds only mermaid.js.
        assert [p.name for p in dir_built.rglob("_*")] == [VENDOR_DIRNAME]

    def test_share_text_names_only_its_own_page(self, unlisted_site):
        """
        The ``Copy share text`` button holds the H1 and the page's own link,
        no AI reader link, and never names another page.
        """
        dir_built = unlisted_site["dir_built"]
        pages = [
            (f"Post {blog_name}", blog_id, "本文链接")
            for sg_name, blog_map in unlisted_site["blog_ids"].items()
            for blog_name, blog_id in blog_map.items()
        ] + [
            (f"Series {sg_name}", sg_id, "本系列链接")
            for sg_name, sg_id in unlisted_site["subgroup_ids"].items()
        ]
        for title, page_id, link_label in pages:
            page_html = (dir_built / page_id / "index.html").read_text(encoding="utf-8")
            share = html.unescape(_SHARE_TEXT_RE.search(page_html).group(1))
            assert share.startswith(f"# {title}\n\n")
            page_url = f"https://{DOMAIN}/{PREFIX}/{page_id}/index.html"
            assert f"- {link_label}: {page_url}\n" in share
            # No AI reader link; the only page named is this one.
            assert AI_READER_BASE_URL not in share
            assert set(_PAGE_REF_RE.findall(_decode(share))) == {page_id}


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.builder",
        preview=False,
    )

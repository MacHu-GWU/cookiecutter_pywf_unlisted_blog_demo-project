# -*- coding: utf-8 -*-

"""
Unit tests for ``cookiecutter_pywf_unlisted_blog_demo.update_subgroup``: the
batch rewrite of each SubGroup's ``## 文章目录`` section.

Every fixture is built under ``tmp_path`` with the three-level layout
``blogs/<group>/<subgroup>/<seq>-<slug>/README.md``, in the YAML front matter
format.
"""

from cookiecutter_pywf_unlisted_blog_demo.update_subgroup import SubGroupUpdateReport
from cookiecutter_pywf_unlisted_blog_demo.update_subgroup import select_toc_blogs
from cookiecutter_pywf_unlisted_blog_demo.update_subgroup import update_all_subgroups

from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.cli import _normalize_str_list
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup
from cookiecutter_pywf_unlisted_blog_demo.scanner import Blog

DOMAIN = "example.com"
PREFIX = "blogs"
VALID_ID_SG = "E3Wq8VmFdVcSgCCU"
VALID_ID_B1 = "ABCDEFGHJKMNPQRS"
VALID_ID_B2 = "TVWXYZ23456789ab"
VALID_ID_B3 = "AAABBBCCCDDDEEE2"


def _link_for(blog_id: str, domain: str = DOMAIN, prefix: str = PREFIX) -> str:
    return f"https://{domain}/{prefix}/{blog_id}/index.html"


def _subgroup_text(blog_id: str, toc: str = "") -> str:
    """A complete SubGroup README.md in the front matter format."""
    return (
        f"---\n"
        f"blog_id: {blog_id}\n"
        f'description: "A test series"\n'
        f'created_at: "2026-05-01"\n'
        f'updated_at: "2026-05-16"\n'
        f"---\n"
        f"\n"
        f"# Test SubGroup\n"
        f"\n"
        f"Intro text.\n"
        f"\n## 文章目录\n"
        f"\n{toc}"
    )


def _blog_text(blog_id: str | None, h1: str | None = "Test Blog") -> str:
    """A Blog README.md in the front matter format; ``None`` drops blog_id / H1."""
    lines = ["---"]
    if blog_id is not None:
        lines.append(f"blog_id: {blog_id}")
    lines += [
        'description: "test"',
        'author: "UbdemoAuthor"',
        'created_at: "2026-05-01"',
        'updated_at: "2026-05-16"',
        "---",
        "",
    ]
    if h1 is not None:
        lines += [f"# {h1}", ""]
    lines += ["## Body", "", "Some content.", ""]
    return "\n".join(lines)


def _write(dir_blogs: Path, rel: str, content: str) -> Path:
    path = dir_blogs / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _make_dir_blogs(tmp_path: Path) -> Path:
    d = tmp_path / "blogs"
    d.mkdir()
    return d


def _run(blogs: Path, **kwargs) -> SubGroupUpdateReport:
    kwargs.setdefault("domain", DOMAIN)
    kwargs.setdefault("prefix", PREFIX)
    return update_all_subgroups(dir_blogs=blogs, **kwargs)


def _toc(sg_path: Path) -> list[tuple[str, str]]:
    doc = parse_subgroup(sg_path.read_text(encoding="utf-8"))
    assert doc.prop.toc.is_valid
    return [(link.title, link.url) for link in doc.prop.toc.value]


def _blog(path: str, text: str) -> Blog:
    return Blog(path=path, doc=parse_blog(text))


# ============================================================================
# select_toc_blogs
# ============================================================================


class TestSelectTocBlogs:
    def test_keeps_valid_in_folder_order(self):
        blogs = [
            _blog("/b/g/sg/01-a", _blog_text(VALID_ID_B1, h1="A")),
            _blog("/b/g/sg/02-b", _blog_text(VALID_ID_B2, h1="B")),
        ]
        assert select_toc_blogs(blogs) == blogs

    def test_skips_blog_without_valid_blog_id_or_h1(self):
        good = _blog("/b/g/sg/01-good", _blog_text(VALID_ID_B1, h1="Good"))
        blogs = [
            _blog("/b/g/sg/00-no-id", _blog_text(None, h1="No ID")),
            good,
            _blog("/b/g/sg/02-bad-id", _blog_text("not-a-valid-id", h1="Bad ID")),
            _blog("/b/g/sg/03-no-h1", _blog_text(VALID_ID_B2, h1=None)),
        ]
        assert select_toc_blogs(blogs) == [good]

    def test_other_fields_do_not_matter(self):
        """Only blog_id and H1 decide; a blog missing e.g. its author still counts."""
        text = _blog_text(VALID_ID_B1, h1="A").replace('author: "UbdemoAuthor"\n', "")
        blog = _blog("/b/g/sg/01-a", text)
        assert blog.doc.metadata.author.is_missing
        assert select_toc_blogs([blog]) == [blog]

    def test_empty(self):
        assert select_toc_blogs([]) == []


# ============================================================================
# Basics
# ============================================================================


class TestBasic:
    def test_empty_dir_blogs(self, tmp_path):
        report = _run(_make_dir_blogs(tmp_path))
        assert report.real_run is False
        assert report.items == []
        assert report.updated_count == 0
        assert report.unchanged_count == 0
        assert report.unmatched == []

    def test_subgroup_with_blogs_updates_toc(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog-a/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))
        _write(blogs, "g/sg/02-blog-b/README.md", _blog_text(VALID_ID_B2, h1="Blog B"))

        report = _run(blogs, verbose=True)
        assert report.real_run is False
        assert len(report.items) == 1
        assert report.items[0].path == sg_path
        assert report.items[0].blog_count == 2
        assert report.items[0].changed is True

    def test_subgroup_no_blogs(self, tmp_path):
        """No blogs: an empty TOC; the file already has an empty one, so no change."""
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))

        report = _run(blogs, real_run=True)
        assert len(report.items) == 1
        assert report.items[0].blog_count == 0
        assert _toc(sg_path) == []

    def test_subgroup_without_readme_skipped(self, tmp_path):
        """A subgroup folder with no README.md is skipped, not created."""
        blogs = _make_dir_blogs(tmp_path)
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        report = _run(blogs, real_run=True, verbose=True)
        assert report.items == []
        assert not (blogs / "g" / "sg" / "README.md").exists()

    def test_unreadable_front_matter_skipped(self, tmp_path):
        """A README whose front matter is not valid YAML is reported, not rewritten."""
        blogs = _make_dir_blogs(tmp_path)
        text = "---\nblog_id: [unclosed\n---\n\n# Broken\n\n## 文章目录\n"
        sg_path = _write(blogs, "g/sg/README.md", text)
        good = _write(blogs, "g/ok/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        report = _run(blogs, real_run=True, verbose=True)

        assert report.unreadable == [sg_path]
        assert [i.path for i in report.items] == [good]
        assert sg_path.read_text(encoding="utf-8") == text


# ============================================================================
# TOC links are derived from blog_id + domain + prefix
# ============================================================================


class TestTocLinks:
    def test_links_derived_from_blog_id(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog-a/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))
        _write(blogs, "g/sg/02-blog-b/README.md", _blog_text(VALID_ID_B2, h1="Blog B"))

        _run(blogs, real_run=True)

        assert _toc(sg_path) == [
            ("Blog A", _link_for(VALID_ID_B1)),
            ("Blog B", _link_for(VALID_ID_B2)),
        ]

    def test_domain_and_prefix_slashes_normalized(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        _run(blogs, domain="cdn.example.org/", prefix="/a/b/", real_run=True)

        assert _toc(sg_path) == [
            ("Blog A", "https://cdn.example.org/a/b/ABCDEFGHJKMNPQRS/index.html"),
        ]

    def test_stale_links_replaced(self, tmp_path):
        """Hand-written or stale TOC entries are replaced by the derived ones."""
        blogs = _make_dir_blogs(tmp_path)
        stale = "- [Old Title](https://old.example.com/x/index.html)\n"
        sg_path = _write(
            blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG, toc=stale)
        )
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        _run(blogs, real_run=True)

        assert _toc(sg_path) == [("Blog A", _link_for(VALID_ID_B1))]

    def test_domain_prefix_change_rewrites_all_links(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog-a/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))
        _write(blogs, "g/sg/02-blog-b/README.md", _blog_text(VALID_ID_B2, h1="Blog B"))
        _run(blogs, real_run=True)

        report = _run(blogs, domain="new.example.net", prefix="p2", real_run=True)

        assert report.updated_count == 1
        assert _toc(sg_path) == [
            ("Blog A", _link_for(VALID_ID_B1, "new.example.net", "p2")),
            ("Blog B", _link_for(VALID_ID_B2, "new.example.net", "p2")),
        ]
        assert DOMAIN + "/" not in sg_path.read_text(encoding="utf-8")


# ============================================================================
# Dry-run vs real-run
# ============================================================================


class TestDryRunVsRealRun:
    def test_dry_run_does_not_write(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))
        original = sg_path.read_text(encoding="utf-8")

        report = _run(blogs, real_run=False, verbose=True)
        assert report.updated_count == 1
        assert sg_path.read_text(encoding="utf-8") == original

    def test_real_run_writes_toc(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        report = _run(blogs, real_run=True, verbose=True)
        assert report.real_run is True
        assert report.updated_count == 1
        assert _toc(sg_path) == [("Blog A", _link_for(VALID_ID_B1))]

    def test_real_run_keeps_metadata(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))
        before = parse_subgroup(sg_path.read_text(encoding="utf-8"))

        _run(blogs, real_run=True)

        after = parse_subgroup(sg_path.read_text(encoding="utf-8"))
        assert after.metadata == before.metadata
        assert after.prop.h1 == before.prop.h1


# ============================================================================
# Idempotence
# ============================================================================


class TestIdempotent:
    def test_second_run_unchanged(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        _run(blogs, real_run=True)
        first = sg_path.read_text(encoding="utf-8")
        report2 = _run(blogs, real_run=True, verbose=True)

        assert report2.updated_count == 0
        assert report2.unchanged_count == 1
        assert report2.items[0].changed is False
        assert sg_path.read_text(encoding="utf-8") == first


# ============================================================================
# Incomplete blogs are skipped
# ============================================================================


class TestSkipIncomplete:
    def test_blogs_without_blog_id_or_h1_skipped(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg_path = _write(blogs, "g/sg/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg/01-good/README.md", _blog_text(VALID_ID_B1, h1="Good Blog"))
        _write(blogs, "g/sg/02-no-id/README.md", _blog_text(None, h1="No ID"))
        _write(blogs, "g/sg/03-no-h1/README.md", _blog_text(VALID_ID_B2, h1=None))
        _write(blogs, "g/sg/04-no-readme/chore.txt", "no README here")

        report = _run(blogs, real_run=True, verbose=True)

        assert report.items[0].blog_count == 1
        assert _toc(sg_path) == [("Good Blog", _link_for(VALID_ID_B1))]


# ============================================================================
# Body preserved
# ============================================================================


class TestBodyPreserved:
    def test_body_preserved_across_updates(self, tmp_path):
        """A blockquote the author wrote in the body survives repeated updates."""
        blogs = _make_dir_blogs(tmp_path)
        text = _subgroup_text(VALID_ID_SG).replace(
            "\nIntro text.\n",
            "\nIntro text.\n\n> See [a doc](https://example.com/doc)\n",
        )
        sg_path = _write(blogs, "g/sg/README.md", text)
        _write(blogs, "g/sg/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog A"))

        _run(blogs, real_run=True)
        first = sg_path.read_text(encoding="utf-8")
        _run(blogs, real_run=True)
        second = sg_path.read_text(encoding="utf-8")

        assert "> See [a doc](https://example.com/doc)" in second
        assert first == second


# ============================================================================
# subgroups filter
# ============================================================================


class TestSubGroupsFilter:
    def _two_subgroups(self, tmp_path):
        blogs = _make_dir_blogs(tmp_path)
        sg1 = _write(blogs, "g/sg1/README.md", _subgroup_text(VALID_ID_SG))
        _write(blogs, "g/sg1/01-blog/README.md", _blog_text(VALID_ID_B1, h1="Blog 1"))
        sg2 = _write(blogs, "g/sg2/README.md", _subgroup_text(VALID_ID_B2))
        _write(blogs, "g/sg2/01-blog/README.md", _blog_text(VALID_ID_B3, h1="Blog 2"))
        return blogs, sg1, sg2

    def test_only_named_subgroup_processed(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)
        report = _run(blogs, subgroups=["g/sg1"])
        assert [i.path.parent.name for i in report.items] == ["sg1"]

    def test_unnamed_subgroup_untouched(self, tmp_path):
        blogs, sg1, sg2 = self._two_subgroups(tmp_path)
        before = sg2.read_text(encoding="utf-8")

        _run(blogs, subgroups=["g/sg1"], real_run=True)

        assert sg2.read_text(encoding="utf-8") == before
        assert _toc(sg1) == [("Blog 1", _link_for(VALID_ID_B1))]

    def test_multiple_names(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)
        report = _run(blogs, subgroups=["g/sg1", "g/sg2"])
        assert len(report.items) == 2

    def test_none_means_all(self, tmp_path):
        blogs, sg1, sg2 = self._two_subgroups(tmp_path)
        report = _run(blogs, subgroups=None, real_run=True)
        assert len(report.items) == 2
        assert all(i.blog_count == 1 for i in report.items)
        assert _toc(sg1) == [("Blog 1", _link_for(VALID_ID_B1))]
        assert _toc(sg2) == [("Blog 2", _link_for(VALID_ID_B3))]

    def test_typo_reported_as_unmatched(self, tmp_path):
        """A typo must not look like a successful no-op: it is reported."""
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)
        report = _run(blogs, subgroups=["g/sg-typo"], verbose=True)
        assert report.unmatched == ["g/sg-typo"]
        assert report.items == []

    def test_partial_typo_still_processes_the_good_one(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)
        report = _run(blogs, subgroups=["g/sg1", "g/nope"])
        assert report.unmatched == ["g/nope"]
        assert len(report.items) == 1

    def test_no_unmatched_when_filter_absent(self, tmp_path):
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)
        assert _run(blogs).unmatched == []

    def test_bare_group_name_matches_nothing(self, tmp_path):
        """The filter takes ``<group>/<subgroup>`` full names; a group name alone is not one."""
        blogs, _sg1, _sg2 = self._two_subgroups(tmp_path)
        report = _run(blogs, subgroups=["g"])
        assert report.unmatched == ["g"]
        assert report.items == []


# ============================================================================
# Multi-value argument normalization in the CLI layer
# ============================================================================


class TestNormalizeStrList:
    def test_none(self):
        assert _normalize_str_list(None) is None

    def test_single_string(self):
        assert _normalize_str_list("a/b") == ["a/b"]

    def test_comma_separated_string(self):
        assert _normalize_str_list("a/b,c/d") == ["a/b", "c/d"]

    def test_whitespace_trimmed(self):
        assert _normalize_str_list(" a/b , c/d ") == ["a/b", "c/d"]

    def test_tuple_from_fire(self):
        assert _normalize_str_list(("a/b", "c/d")) == ["a/b", "c/d"]

    def test_list(self):
        assert _normalize_str_list(["a/b"]) == ["a/b"]

    def test_empty_string_means_no_filter(self):
        assert _normalize_str_list("") is None

    def test_empty_list_means_no_filter(self):
        assert _normalize_str_list([]) is None


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.update_subgroup",
        preview=False,
    )

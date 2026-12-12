# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import BuildManifest
from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import BuiltObject
from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import check_build_is_fresh
from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import fingerprint_sources
from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import manifest_path
from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import read_build_manifest
from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import StaleBuildError
from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import write_build_manifest

from cookiecutter_pywf_unlisted_blog_demo.m12_ids import hash_search_slug
from cookiecutter_pywf_unlisted_blog_demo.m14_files import hash_file
import os
import pytest
from pathlib import Path


DOMAIN = "blogs.example.com"

PREFIX = "blogs"


def _tree(tmp_path: Path) -> Path:
    blog = tmp_path / "blogs" / "g" / "sg" / "01-post"
    blog.mkdir(parents=True)
    (blog / "README.md").write_text("# Post\n", encoding="utf-8")
    (blog / "cover.png").write_bytes(b"png")
    (blog / "_plan.md").write_text("plan\n", encoding="utf-8")
    return tmp_path / "blogs"


def _bump(path: Path, text: str) -> None:
    """Rewrite a file and move its mtime forward, as a later edit would."""
    path.write_text(text, encoding="utf-8")
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))


def test_manifest_path_is_next_to_the_output(tmp_path):
    assert manifest_path(tmp_path / "blogs") == tmp_path / "blogs-manifest.json"


class TestFingerprint:
    def test_changes_with_a_readme_or_an_asset(self, tmp_path):
        dir_blogs = _tree(tmp_path)
        before = fingerprint_sources(dir_blogs)
        _bump(dir_blogs / "g/sg/01-post/README.md", "# Post 2\n")
        after_readme = fingerprint_sources(dir_blogs)
        assert after_readme != before
        (dir_blogs / "g/sg/01-post/new.svg").write_text("<svg/>", encoding="utf-8")
        assert fingerprint_sources(dir_blogs) != after_readme

    def test_ignores_local_only_files(self, tmp_path):
        dir_blogs = _tree(tmp_path)
        before = fingerprint_sources(dir_blogs)
        _bump(dir_blogs / "g/sg/01-post/_plan.md", "plan v2\n")
        (dir_blogs / "g/sg/01-post/notes.txt").write_text("x", encoding="utf-8")
        assert fingerprint_sources(dir_blogs) == before


class TestWriteRead:
    def test_round_trip(self, tmp_path):
        dir_blogs = _tree(tmp_path)
        dir_built = tmp_path / "out"
        path = write_build_manifest(
            dir_built, dir_blogs, DOMAIN, PREFIX, skipped=["a"], drafts=["b"]
        )
        assert path == manifest_path(dir_built)
        assert read_build_manifest(dir_built) == BuildManifest(
            domain=DOMAIN,
            prefix=PREFIX,
            fingerprint=fingerprint_sources(dir_blogs),
            skipped=["a"],
            drafts=["b"],
        )

    def test_missing(self, tmp_path):
        assert read_build_manifest(tmp_path / "out") is None


def test_objects_round_trip(tmp_path):
    dir_blogs = _tree(tmp_path)
    out = tmp_path / "out"
    f = tmp_path / "f.bin"
    f.write_bytes(b"abc")
    md5, size = hash_file(f)
    assert (md5, size) == ("900150983cd24fb0d6963f7d28e17f72", 3)
    obj = BuiltObject(
        key="id/index.html",
        source="blogs/x/README.md",
        blog_id="id",
        md5=md5,
        size=size,
    )
    write_build_manifest(out, dir_blogs, DOMAIN, PREFIX, objects=[obj])
    assert read_build_manifest(out).objects == [obj]


class TestCheckBuildIsFresh:
    def test_fresh(self, tmp_path):
        dir_blogs = _tree(tmp_path)
        dir_built = tmp_path / "out"
        write_build_manifest(dir_built, dir_blogs, DOMAIN, PREFIX)
        manifest = check_build_is_fresh(dir_built, dir_blogs, DOMAIN, f"/{PREFIX}/")
        assert manifest.domain == DOMAIN

    def test_no_manifest(self, tmp_path):
        with pytest.raises(StaleBuildError, match="No build manifest"):
            check_build_is_fresh(tmp_path / "out", _tree(tmp_path), DOMAIN, PREFIX)

    @pytest.mark.parametrize(
        "domain, prefix",
        [("other.example.com", PREFIX), (DOMAIN, "other")],
    )
    def test_other_config(self, tmp_path, domain, prefix):
        dir_blogs = _tree(tmp_path)
        write_build_manifest(tmp_path / "out", dir_blogs, DOMAIN, PREFIX)
        with pytest.raises(StaleBuildError, match="the config now says"):
            check_build_is_fresh(tmp_path / "out", dir_blogs, domain, prefix)

    def test_search_slug_must_match_without_being_stored(self, tmp_path):
        dir_blogs = _tree(tmp_path)
        out = tmp_path / "out"
        write_build_manifest(out, dir_blogs, DOMAIN, PREFIX, search_slug="s1")
        assert "s1" not in manifest_path(out).read_text("utf-8")
        assert read_build_manifest(out).search_slug_sha256 == hash_search_slug("s1")
        check_build_is_fresh(out, dir_blogs, DOMAIN, PREFIX, search_slug="s1")
        with pytest.raises(StaleBuildError, match="not set now"):
            check_build_is_fresh(out, dir_blogs, DOMAIN, PREFIX, search_slug="")
        with pytest.raises(StaleBuildError, match="rotated"):
            check_build_is_fresh(out, dir_blogs, DOMAIN, PREFIX, search_slug="s2")
        write_build_manifest(out, dir_blogs, DOMAIN, PREFIX)
        with pytest.raises(StaleBuildError, match="ran without it"):
            check_build_is_fresh(out, dir_blogs, DOMAIN, PREFIX, search_slug="s1")
        assert hash_search_slug("") == ""

    def test_sources_changed(self, tmp_path):
        dir_blogs = _tree(tmp_path)
        write_build_manifest(tmp_path / "out", dir_blogs, DOMAIN, PREFIX)
        _bump(dir_blogs / "g/sg/01-post/README.md", "# Edited\n")
        with pytest.raises(StaleBuildError, match="changed since the last build"):
            check_build_is_fresh(tmp_path / "out", dir_blogs, DOMAIN, PREFIX)


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest",
        preview=False,
    )

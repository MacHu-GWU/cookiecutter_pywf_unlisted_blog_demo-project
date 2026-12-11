# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.url_field import read_blog_id
from cookiecutter_pywf_unlisted_blog_demo.url_field import set_url_line
from cookiecutter_pywf_unlisted_blog_demo.url_field import sync_url_field

from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_subgroup

BLOG_ID = "Hq7RtYp3MxVb9KcW"
DOMAIN = "blogs.example.com"
PREFIX = "blogs"
URL = f"https://{DOMAIN}/{PREFIX}/{BLOG_ID}/index.html"

BODY = "\n# Title\n\nBody with url: not front matter.\n"


def _doc(*front: str) -> str:
    return "---\n" + "".join(f"{line}\n" for line in front) + "---\n" + BODY


class TestReadBlogId:
    def test_valid(self):
        assert read_blog_id(_doc(f"blog_id: {BLOG_ID}")) == BLOG_ID

    def test_quoted(self):
        assert read_blog_id(_doc(f'blog_id: "{BLOG_ID}"')) == BLOG_ID

    def test_no_front_matter(self):
        assert read_blog_id("# Title\n") is None
        assert read_blog_id("") is None

    def test_unclosed_front_matter(self):
        assert read_blog_id(f"---\nblog_id: {BLOG_ID}\n# Title\n") is None

    def test_missing_empty_or_invalid(self):
        assert read_blog_id(_doc('description: "d"')) is None
        assert read_blog_id(_doc("blog_id:")) is None
        assert read_blog_id(_doc("blog_id: too-short")) is None

    def test_unreadable_yaml(self):
        assert read_blog_id(_doc("blog_id: [unclosed")) is None
        assert read_blog_id(_doc("- a list")) is None


class TestSetUrlLine:
    def test_inserts_right_below_blog_id(self):
        text = _doc(f"blog_id: {BLOG_ID}", 'description: "d"')
        assert set_url_line(text, URL) == _doc(
            f"blog_id: {BLOG_ID}", f"url: {URL}", 'description: "d"'
        )

    def test_replaces_stale_line(self):
        text = _doc(f"blog_id: {BLOG_ID}", "url: https://old.example.com/x")
        assert set_url_line(text, URL) == _doc(f"blog_id: {BLOG_ID}", f"url: {URL}")

    def test_moves_misplaced_line_and_drops_duplicates(self):
        text = _doc(
            "url: https://a.example.com/",
            f"blog_id: {BLOG_ID}",
            'description: "d"',
            "url: https://b.example.com/",
        )
        assert set_url_line(text, URL) == _doc(
            f"blog_id: {BLOG_ID}", f"url: {URL}", 'description: "d"'
        )

    def test_idempotent(self):
        once = set_url_line(_doc(f"blog_id: {BLOG_ID}"), URL)
        assert set_url_line(once, URL) == once

    def test_body_untouched(self):
        """A ``url:`` text in the body is not front matter."""
        out = set_url_line(_doc(f"blog_id: {BLOG_ID}"), URL)
        assert out.endswith(BODY)

    def test_no_anchor_returns_text_as_is(self):
        no_front_matter = "# Title\n\nurl: x\n"
        assert set_url_line(no_front_matter, URL) == no_front_matter
        no_blog_id = _doc('description: "d"')
        assert set_url_line(no_blog_id, URL) == no_blog_id

    def test_result_parses(self):
        out = set_url_line(_doc(f"blog_id: {BLOG_ID}", 'description: "d"'), URL)
        md = parse_subgroup(out).metadata
        assert md.url.is_valid
        assert md.url.value == URL
        assert md.blog_id.value == BLOG_ID


class TestSyncUrlField:
    def test_real_run_writes(self, tmp_path):
        path = tmp_path / "README.md"
        path.write_text(_doc(f"blog_id: {BLOG_ID}"), encoding="utf-8")
        assert sync_url_field(path, domain=DOMAIN, prefix=PREFIX) is True
        assert path.read_text(encoding="utf-8") == _doc(
            f"blog_id: {BLOG_ID}", f"url: {URL}"
        )
        # Second run: already current.
        assert sync_url_field(path, domain=DOMAIN, prefix=PREFIX) is False

    def test_dry_run_reports_without_writing(self, tmp_path):
        path = tmp_path / "README.md"
        original = _doc(f"blog_id: {BLOG_ID}")
        path.write_text(original, encoding="utf-8")
        assert sync_url_field(path, domain=DOMAIN, prefix=PREFIX, real_run=False)
        assert path.read_text(encoding="utf-8") == original

    def test_new_domain_refreshes(self, tmp_path):
        path = tmp_path / "README.md"
        path.write_text(_doc(f"blog_id: {BLOG_ID}"), encoding="utf-8")
        sync_url_field(path, domain=DOMAIN, prefix=PREFIX)
        assert sync_url_field(path, domain="new.example.com", prefix="p") is True
        text = path.read_text(encoding="utf-8")
        assert f"url: https://new.example.com/p/{BLOG_ID}/index.html\n" in text
        assert URL not in text

    def test_without_valid_blog_id_is_left_alone(self, tmp_path):
        path = tmp_path / "README.md"
        original = _doc("blog_id:", 'author: "a"')
        path.write_text(original, encoding="utf-8")
        assert sync_url_field(path, domain=DOMAIN, prefix=PREFIX) is False
        assert path.read_text(encoding="utf-8") == original

    def test_blog_keeps_every_other_field(self, tmp_path):
        path = tmp_path / "README.md"
        path.write_text(
            _doc(
                f"blog_id: {BLOG_ID}",
                'description: "d"',
                'author: "a"',
                'created_at: "2026-01-01"',
                'updated_at: "2026-01-02"',
            ),
            encoding="utf-8",
        )
        sync_url_field(path, domain=DOMAIN, prefix=PREFIX)
        doc = parse_blog(path.read_text(encoding="utf-8"))
        for name in ("blog_id", "url", "description", "author"):
            assert getattr(doc.metadata, name).is_valid, name
        assert doc.prop.h1.value == "Title"


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.url_field",
        preview=False,
    )

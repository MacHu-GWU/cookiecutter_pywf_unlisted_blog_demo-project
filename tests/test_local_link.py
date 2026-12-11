# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.local_link import format_local_link_line
from cookiecutter_pywf_unlisted_blog_demo.local_link import read_blog_id
from cookiecutter_pywf_unlisted_blog_demo.local_link import set_local_link
from cookiecutter_pywf_unlisted_blog_demo.local_link import strip_local_link
from cookiecutter_pywf_unlisted_blog_demo.local_link import sync_local_link

from cookiecutter_pywf_unlisted_blog_demo.emitter import emit_blog
from cookiecutter_pywf_unlisted_blog_demo.parser import parse_blog

BLOG_ID = "Hq7RtYp3MxVb9KcW"
DOMAIN = "blogs.example.com"
PREFIX = "blogs"
URL = f"https://{DOMAIN}/{PREFIX}/{BLOG_ID}/index.html"
LINK = f"🔗 <{URL}> <!-- local-link -->"

FRONT = f"---\nblog_id: {BLOG_ID}\n---\n\n"


def test_format_local_link_line():
    assert format_local_link_line(URL) == LINK


class TestReadBlogId:
    def test_valid(self):
        assert read_blog_id(FRONT + "# T\n") == BLOG_ID

    def test_quoted(self):
        assert read_blog_id(f'---\nblog_id: "{BLOG_ID}"\n---\n') == BLOG_ID

    def test_no_front_matter(self):
        assert read_blog_id("# Title\n") is None
        assert read_blog_id("") is None

    def test_unclosed_front_matter(self):
        assert read_blog_id(f"---\nblog_id: {BLOG_ID}\n# Title\n") is None

    def test_missing_empty_or_invalid(self):
        assert read_blog_id('---\ndescription: "d"\n---\n') is None
        assert read_blog_id("---\nblog_id:\n---\n") is None
        assert read_blog_id("---\nblog_id: too-short\n---\n") is None

    def test_unreadable_yaml(self):
        assert read_blog_id("---\nblog_id: [unclosed\n---\n") is None
        assert read_blog_id("---\n- a list\n---\n") is None


class TestSetLocalLink:
    def test_inserts_right_below_h1(self):
        text = FRONT + "# T\n\nBody.\n"
        assert set_local_link(text, URL) == FRONT + f"# T\n\n{LINK}\n\nBody.\n"

    def test_replaces_stale_link(self):
        old = format_local_link_line("https://old.example.com/x")
        text = FRONT + f"# T\n\n{old}\n\nBody.\n"
        assert set_local_link(text, URL) == FRONT + f"# T\n\n{LINK}\n\nBody.\n"

    def test_moves_misplaced_link_and_drops_duplicates(self):
        text = FRONT + f"# T\n\nBody.\n\n{LINK}\n\nMore.\n{LINK}\n"
        assert set_local_link(text, URL) == (
            FRONT + f"# T\n\n{LINK}\n\nBody.\n\nMore.\n"
        )

    def test_idempotent(self):
        once = set_local_link(FRONT + "# T\n\nBody.\n", URL)
        assert set_local_link(once, URL) == once

    def test_h1_only(self):
        assert set_local_link(FRONT + "# T", URL) == FRONT + f"# T\n\n{LINK}\n"

    def test_without_front_matter(self):
        assert set_local_link("# T\n\nBody.\n", URL) == f"# T\n\n{LINK}\n\nBody.\n"

    def test_collapses_blank_lines_after_h1(self):
        text = FRONT + "# T\n\n\n\nBody.\n"
        assert set_local_link(text, URL) == FRONT + f"# T\n\n{LINK}\n\nBody.\n"

    def test_no_h1_returns_text_as_is(self):
        for text in (FRONT, FRONT + "Body first.\n\n# T\n", "", "\n\n"):
            assert set_local_link(text, URL) == text


class TestStripLocalLink:
    def test_undoes_set(self):
        for text in (
            FRONT + "# T\n\nBody.\n",
            FRONT + "# T\n",
            "# T\n\n## 1. A\n\ntext\n",
        ):
            assert strip_local_link(set_local_link(text, URL)) == text

    def test_link_last_line_takes_the_blank_before_it(self):
        assert strip_local_link(f"# T\n\n{LINK}\n") == "# T\n"
        assert strip_local_link(f"# T\n\n{LINK}") == "# T\n"

    def test_link_without_neighbouring_blank(self):
        assert strip_local_link(f"# T\n{LINK}\nBody.\n") == "# T\nBody.\n"

    def test_text_without_link_unchanged(self):
        text = FRONT + "# T\n\nA line mentioning <!-- comments --> only.\n"
        assert strip_local_link(text) == text


class TestSyncLocalLink:
    def test_real_run_writes(self, tmp_path):
        path = tmp_path / "README.md"
        path.write_text(FRONT + "# T\n\nBody.\n", encoding="utf-8")
        assert sync_local_link(path, domain=DOMAIN, prefix=PREFIX) is True
        assert path.read_text(encoding="utf-8") == (FRONT + f"# T\n\n{LINK}\n\nBody.\n")
        # Second run: already current.
        assert sync_local_link(path, domain=DOMAIN, prefix=PREFIX) is False

    def test_dry_run_reports_without_writing(self, tmp_path):
        path = tmp_path / "README.md"
        original = FRONT + "# T\n\nBody.\n"
        path.write_text(original, encoding="utf-8")
        assert sync_local_link(path, domain=DOMAIN, prefix=PREFIX, real_run=False)
        assert path.read_text(encoding="utf-8") == original

    def test_new_domain_refreshes(self, tmp_path):
        path = tmp_path / "README.md"
        path.write_text(FRONT + "# T\n\nBody.\n", encoding="utf-8")
        sync_local_link(path, domain=DOMAIN, prefix=PREFIX)
        assert sync_local_link(path, domain="new.example.com", prefix="p") is True
        text = path.read_text(encoding="utf-8")
        assert f"<https://new.example.com/p/{BLOG_ID}/index.html>" in text
        assert URL not in text

    def test_without_valid_blog_id_is_left_alone(self, tmp_path):
        path = tmp_path / "README.md"
        original = "---\nblog_id:\n---\n\n# T\n"
        path.write_text(original, encoding="utf-8")
        assert sync_local_link(path, domain=DOMAIN, prefix=PREFIX) is False
        assert path.read_text(encoding="utf-8") == original


class TestToolsKeepTheLine:
    def test_parse_and_emit_round_trip(self):
        """repair / update-subgroup / migrate write back through the emitter."""
        text = set_local_link(
            FRONT.replace("---\n\n", 'description: "d"\n---\n\n', 1) + "# T\n\nBody.\n",
            URL,
        )
        doc = parse_blog(text)
        assert doc.prop.body.is_valid
        assert LINK in emit_blog(doc)

    def test_body_of_only_the_link_is_missing_but_kept(self):
        doc = parse_blog(FRONT + f"# T\n\n{LINK}\n")
        assert doc.prop.body.is_missing
        assert LINK in emit_blog(doc)


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.local_link",
        preview=False,
    )

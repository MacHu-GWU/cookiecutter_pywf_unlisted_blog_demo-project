# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m65_local_link_sync`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m65_local_link_sync import sync_local_link


BLOG_ID = "Hq7RtYp3MxVb9KcW"

DOMAIN = "blogs.example.com"

PREFIX = "blogs"

URL = f"https://{DOMAIN}/{PREFIX}/{BLOG_ID}/index.html"

LINK = f"🔗 <{URL}> <!-- local-link -->"

FRONT = f"---\nblog_id: {BLOG_ID}\n---\n\n"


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


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m65_local_link_sync",
        preview=False,
    )

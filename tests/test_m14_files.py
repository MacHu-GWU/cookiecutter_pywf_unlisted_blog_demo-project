# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m14_files`.
"""

from cookiecutter_pywf_unlisted_blog_demo.m14_files import hash_file
from cookiecutter_pywf_unlisted_blog_demo.m14_files import is_copyable_asset
from cookiecutter_pywf_unlisted_blog_demo.m14_files import is_valid_blog_folder_name
from cookiecutter_pywf_unlisted_blog_demo.m14_files import is_valid_group_folder_name
from cookiecutter_pywf_unlisted_blog_demo.m14_files import md5_of_bytes

import pytest
from pathlib import Path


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
            ("viz.html", False),  # the suffix marker needs a name before it
            ("notes.txt", False),
            (".DS_Store", False),
            ("README.md", False),  # index.md is written by the builder
            ("index.md", False),
            ("_plan.md", False),
            ("NOTES.MD", False),
        ],
    )
    def test_matrix(self, name, expected):
        assert is_copyable_asset(Path(name)) is expected


def test_md5_of_bytes_and_hash_file(tmp_path):
    assert md5_of_bytes(b"abc") == "900150983cd24fb0d6963f7d28e17f72"
    f = tmp_path / "f.bin"
    f.write_bytes(b"abc")
    assert hash_file(f) == ("900150983cd24fb0d6963f7d28e17f72", 3)


@pytest.mark.parametrize(
    "name, group_ok, blog_ok",
    [
        ("sample-group", True, False),
        ("01-intro", True, True),
        (".hidden", False, False),
        ("bad_name", False, False),
    ],
)
def test_folder_name_rules(name, group_ok, blog_ok):
    assert is_valid_group_folder_name(name) is group_ok
    assert is_valid_blog_folder_name(name) is blog_ok


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m14_files",
        preview=False,
    )

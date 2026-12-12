# -*- coding: utf-8 -*-

"""
Tests for :mod:`cookiecutter_pywf_unlisted_blog_demo.m71_r2` (moto, no network).
"""

import pytest
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.tests.mock_aws import BaseMockAwsTest
from cookiecutter_pywf_unlisted_blog_demo.m71_r2 import delete_keys
from cookiecutter_pywf_unlisted_blog_demo.m71_r2 import guess_content_type
from cookiecutter_pywf_unlisted_blog_demo.m71_r2 import IMMUTABLE_CACHE_CONTROL
from cookiecutter_pywf_unlisted_blog_demo.m71_r2 import list_remote_etags
from cookiecutter_pywf_unlisted_blog_demo.m71_r2 import put_object_with_md5

from cookiecutter_pywf_unlisted_blog_demo.m14_files import md5_of_bytes


@pytest.mark.parametrize(
    "name, expected",
    [
        ("index.html", "text/html; charset=utf-8"),
        ("index.md", "text/markdown; charset=utf-8"),
        ("a.PNG", "image/png"),
        ("data.json", "application/json"),
        ("blob.unknownext", "application/octet-stream"),
    ],
)
def test_guess_content_type(name, expected):
    assert guess_content_type(Path(name)) == expected


class TestR2(BaseMockAwsTest):
    use_mock = True
    bucket = "ubdemo-seed-bucket"

    @classmethod
    def setup_class_post_hook(cls):
        cls.create_s3_bucket(bucket_name=cls.bucket)

    def test_put_list_delete(self):
        body = b"<html>x</html>"
        put_object_with_md5(
            self.s3_client,
            self.bucket,
            "r2-test/a/index.html",
            body,
            md5_of_bytes(body),
            "text/html; charset=utf-8",
            cache_control=IMMUTABLE_CACHE_CONTROL,
        )
        put_object_with_md5(
            self.s3_client,
            self.bucket,
            "r2-test-backup/b.html",
            body,
            md5_of_bytes(body),
            "text/html; charset=utf-8",
        )
        obj = self.s3_client.get_object(Bucket=self.bucket, Key="r2-test/a/index.html")
        assert obj["CacheControl"] == IMMUTABLE_CACHE_CONTROL
        # Only keys under "<prefix>/": a sibling prefix never matches.
        etags = list_remote_etags(self.s3_client, self.bucket, "r2-test")
        assert etags == {"r2-test/a/index.html": md5_of_bytes(body)}
        assert delete_keys(self.s3_client, self.bucket, list(etags)) == list(etags)
        assert list_remote_etags(self.s3_client, self.bucket, "r2-test") == {}
        assert delete_keys(self.s3_client, self.bucket, []) == []


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m71_r2",
        preview=False,
    )

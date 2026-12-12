# -*- coding: utf-8 -*-

"""
Unit tests for the publish and orphan cleanup pipeline of
``cookiecutter_pywf_unlisted_blog_demo.m72_publisher``.

moto's :class:`BaseMockAwsTest` intercepts the boto3 calls, so no R2
credentials are needed. Each test makes its own local build fixture
(``tmp_path``), calls :func:`publish_all_blogs` / :func:`delete_r2_orphans`,
then checks the keys, bodies and Content-Types through the mocked
``s3_client``.
"""

from cookiecutter_pywf_unlisted_blog_demo.m72_publisher import _MAX_OBJECT_BYTES
from cookiecutter_pywf_unlisted_blog_demo.m72_publisher import (
    BuildArtifactsMissingError,
)
from cookiecutter_pywf_unlisted_blog_demo.m72_publisher import delete_r2_orphans
from cookiecutter_pywf_unlisted_blog_demo.m72_publisher import DeleteReport
from cookiecutter_pywf_unlisted_blog_demo.m72_publisher import publish_all_blogs
from cookiecutter_pywf_unlisted_blog_demo.m72_publisher import PublishReport
from cookiecutter_pywf_unlisted_blog_demo.m72_publisher import UnsafeDeleteError

import pytest
import base64
import hashlib
import re
import shutil
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.constants import LOCAL_LINK_MARKER
from cookiecutter_pywf_unlisted_blog_demo.constants import MERMAID_VENDOR_PATH
from cookiecutter_pywf_unlisted_blog_demo.constants import SEARCH_SLUG_LENGTH
from cookiecutter_pywf_unlisted_blog_demo.constants import VENDOR_DIRNAME
from cookiecutter_pywf_unlisted_blog_demo.paths import path_enum
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import is_valid_blog_id
from cookiecutter_pywf_unlisted_blog_demo.m12_ids import new_blog_id
from cookiecutter_pywf_unlisted_blog_demo.m61_build_manifest import StaleBuildError
from cookiecutter_pywf_unlisted_blog_demo.m64_update_subgroup import (
    update_all_subgroups,
)
from cookiecutter_pywf_unlisted_blog_demo.m67_builder import build_all_blogs
from cookiecutter_pywf_unlisted_blog_demo.tests.mock_aws import BaseMockAwsTest


BUCKET = "ubdemo-seed-bucket"

PREFIX = "public-blogs"

DOMAIN = "ubdemo-blogs.example.com"

_PACKAGED_MERMAID_JS = path_enum.dir_package / "static" / "mermaid.min.js"

BLOG_ID_A = "xY8kP2mNqR4tWvZ7"

BLOG_ID_B = "9aQ3rB7nT2vXkLpM"


def _make_built_dir(root: Path) -> Path:
    """A two-blog local build fixture, shaped like the build output."""
    dir_built = root / "blogs"
    (dir_built / BLOG_ID_A).mkdir(parents=True)
    (dir_built / BLOG_ID_A / "index.html").write_text(
        "<html><body>A</body></html>", encoding="utf-8"
    )
    (dir_built / BLOG_ID_A / "screenshot-1.webp").write_bytes(b"\x00\x01webp-A")
    (dir_built / BLOG_ID_B).mkdir(parents=True)
    (dir_built / BLOG_ID_B / "index.html").write_text(
        "<html><body>B</body></html>", encoding="utf-8"
    )
    (dir_built / BLOG_ID_B / "cover.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    return dir_built


class TestPublish(BaseMockAwsTest):
    use_mock = True

    @classmethod
    def setup_class_post_hook(cls):
        cls.create_s3_bucket(bucket_name=BUCKET)

    def _list_keys(self) -> list[str]:
        resp = self.s3_client.list_objects_v2(Bucket=BUCKET, Prefix=PREFIX)
        return sorted(o["Key"] for o in resp.get("Contents", []))

    def _clear_bucket(self):
        """Empty the bucket between tests so they never see each other's objects."""
        resp = self.s3_client.list_objects_v2(Bucket=BUCKET)
        for obj in resp.get("Contents", []):
            self.s3_client.delete_object(Bucket=BUCKET, Key=obj["Key"])

    def setup_method(self, method):
        self._clear_bucket()

    def test_publish_real_run_uploads_all_files(self, tmp_path):
        dir_built = _make_built_dir(tmp_path)
        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )

        assert isinstance(report, PublishReport)
        assert report.real_run is True
        assert len(report.uploaded) == 4
        assert report.skipped == []

        assert self._list_keys() == [
            f"{PREFIX}/{BLOG_ID_B}/cover.png",
            f"{PREFIX}/{BLOG_ID_B}/index.html",
            f"{PREFIX}/{BLOG_ID_A}/index.html",
            f"{PREFIX}/{BLOG_ID_A}/screenshot-1.webp",
        ]

        obj = self.s3_client.get_object(
            Bucket=BUCKET, Key=f"{PREFIX}/{BLOG_ID_A}/index.html"
        )
        assert obj["Body"].read() == b"<html><body>A</body></html>"
        assert obj["ContentType"].startswith("text/html")

        # ETag == MD5 (guaranteed by a single-part PutObject)
        body = b"<html><body>A</body></html>"
        expected_md5 = hashlib.md5(body).hexdigest()
        assert obj["ETag"].strip('"') == expected_md5

        img = self.s3_client.get_object(
            Bucket=BUCKET, Key=f"{PREFIX}/{BLOG_ID_A}/screenshot-1.webp"
        )
        assert img["ContentType"] == "image/webp"

    def test_threaded_and_serial_runs_give_the_same_report(self, tmp_path):
        """Hashing / uploading in threads changes no result and no order."""
        dir_built = _make_built_dir(tmp_path)
        kwargs = dict(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
        )
        serial = publish_all_blogs(**kwargs, workers=1)
        threaded = publish_all_blogs(**kwargs, workers=8)
        assert serial == threaded
        keys = [u.s3_key for u in threaded.uploaded]
        assert keys == sorted(keys)

        publish_all_blogs(**kwargs, real_run=True, workers=8)
        assert len(self._list_keys()) == 4
        again = publish_all_blogs(**kwargs, real_run=True, workers=8)
        assert again.uploaded == []
        assert [s.s3_key for s in again.skipped] == keys

    def test_upload_sends_the_md5_from_the_hashing_stage(self, tmp_path, monkeypatch):
        """
        Each PutObject carries, as ``ContentMD5``, the digest computed in the
        hashing stage, not one of the bytes read at upload time: if a file
        changes in between, R2 refuses the body (moto does not check it, so
        the test checks what is sent).
        """
        from cookiecutter_pywf_unlisted_blog_demo import m72_publisher as publisher

        dir_built = _make_built_dir(tmp_path)
        original = publisher._hash_local_file
        hashed: dict[str, str] = {}

        def hash_then_change(path):
            local = original(path)
            hashed[path.name + path.parent.name] = base64.b64encode(
                local.md5_digest
            ).decode("ascii")
            path.write_bytes(path.read_bytes() + b"changed")
            return local

        sent: list[tuple[str, str]] = []
        original_put = self.s3_client.put_object

        def recording_put(**kwargs):
            sent.append((kwargs["Key"], kwargs["ContentMD5"]))
            return original_put(**kwargs)

        monkeypatch.setattr(publisher, "_hash_local_file", hash_then_change)
        monkeypatch.setattr(self.s3_client, "put_object", recording_put)
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
            workers=4,
        )
        assert len(sent) == 4
        for key, content_md5 in sent:
            blog_id, name = key.split("/")[-2:]
            assert content_md5 == hashed[name + blog_id]

    def test_publish_default_is_dry_run(self, tmp_path):
        """Without real_run it is a dry-run: nothing is written remotely."""
        dir_built = _make_built_dir(tmp_path)
        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
        )
        assert report.real_run is False
        assert len(report.uploaded) == 4
        assert self._list_keys() == []

    def test_publish_is_idempotent(self, tmp_path):
        """Publishing the same output twice: every ETag matches, all skipped."""
        dir_built = _make_built_dir(tmp_path)
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        assert report.uploaded == []
        assert len(report.skipped) == 4

    def test_publish_report_surfaces_full_public_url(self, tmp_path):
        """Every uploaded / skipped item carries ``s3_url``, a clickable public URL."""
        dir_built = _make_built_dir(tmp_path)
        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        for u in report.uploaded:
            assert u.s3_url == f"https://{DOMAIN}/{u.s3_key}"
            assert u.s3_url.startswith(f"https://{DOMAIN}/")

        # On the second run, skipped items carry s3_url too
        report2 = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        for s in report2.skipped:
            assert s.s3_url == f"https://{DOMAIN}/{s.s3_key}"

    def test_publish_distinguishes_create_vs_update(self, tmp_path):
        """A new object is action=create; an existing one with other content is action=update."""
        dir_built = _make_built_dir(tmp_path)
        # Put an old A/index.html on R2 that differs from the local one
        old_key = f"{PREFIX}/{BLOG_ID_A}/index.html"
        self.s3_client.put_object(Bucket=BUCKET, Key=old_key, Body=b"<html>OLD</html>")

        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        actions = {u.s3_key: u.action for u in report.uploaded}
        # A/index.html is an update (exists remotely, content differs)
        assert actions[old_key] == "update"
        # A/screenshot, B/index, B/cover are creates
        assert actions[f"{PREFIX}/{BLOG_ID_A}/screenshot-1.webp"] == "create"
        assert actions[f"{PREFIX}/{BLOG_ID_B}/index.html"] == "create"
        assert actions[f"{PREFIX}/{BLOG_ID_B}/cover.png"] == "create"

    def test_publish_uses_single_list_call_not_per_file_head(
        self, tmp_path, monkeypatch
    ):
        """Efficiency invariant: one publish makes one ListObjectsV2 call and no HeadObject."""
        dir_built = _make_built_dir(tmp_path)

        list_call_count = {"n": 0}
        head_call_count = {"n": 0}

        original_get_paginator = self.s3_client.get_paginator

        def counting_get_paginator(name, *args, **kwargs):
            if name == "list_objects_v2":
                list_call_count["n"] += 1
            return original_get_paginator(name, *args, **kwargs)

        original_head = self.s3_client.head_object

        def counting_head(*args, **kwargs):
            head_call_count["n"] += 1
            return original_head(*args, **kwargs)

        monkeypatch.setattr(self.s3_client, "get_paginator", counting_get_paginator)
        monkeypatch.setattr(self.s3_client, "head_object", counting_head)

        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        assert list_call_count["n"] == 1, "expected exactly one ListObjectsV2"
        assert head_call_count["n"] == 0, "expected zero HeadObject calls"

    def test_publish_uploads_only_changed_files(self, tmp_path):
        """After one post changes, only its changed object is uploaded again; the rest is skipped."""
        dir_built = _make_built_dir(tmp_path)
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )

        (dir_built / BLOG_ID_A / "index.html").write_text(
            "<html><body>A-updated</body></html>", encoding="utf-8"
        )

        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        uploaded_keys = sorted(u.s3_key for u in report.uploaded)
        skipped_keys = sorted(s.s3_key for s in report.skipped)
        assert uploaded_keys == [f"{PREFIX}/{BLOG_ID_A}/index.html"]
        assert skipped_keys == [
            f"{PREFIX}/{BLOG_ID_B}/cover.png",
            f"{PREFIX}/{BLOG_ID_B}/index.html",
            f"{PREFIX}/{BLOG_ID_A}/screenshot-1.webp",
        ]

        obj = self.s3_client.get_object(
            Bucket=BUCKET, Key=f"{PREFIX}/{BLOG_ID_A}/index.html"
        )
        assert obj["Body"].read() == b"<html><body>A-updated</body></html>"

    def test_publish_does_not_delete_orphans(self, tmp_path):
        """publish never deletes a remote object missing locally (orphan cleanup is a separate function)."""
        orphan_key = f"{PREFIX}/old-orphan-blog/index.html"
        self.s3_client.put_object(Bucket=BUCKET, Key=orphan_key, Body=b"stale")

        dir_built = _make_built_dir(tmp_path)
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )

        assert orphan_key in self._list_keys()

    def test_publish_strips_slash_in_prefix(self, tmp_path):
        dir_built = _make_built_dir(tmp_path)
        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=f"/{PREFIX}/",
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        assert report.prefix == PREFIX
        for u in report.uploaded:
            assert "//" not in u.s3_key
            assert not u.s3_key.startswith("/")

    def test_publish_skips_dotfile_at_root_of_dir_built(self, tmp_path):
        """Root-level clutter such as ``tmp/build/blogs/.DS_Store`` is never uploaded."""
        dir_built = _make_built_dir(tmp_path)
        (dir_built / ".DS_Store").write_bytes(b"\x00")
        (dir_built / "stray.html").write_text("oops", encoding="utf-8")

        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        keys = self._list_keys()
        for k in keys:
            assert ".DS_Store" not in k
            assert "stray.html" not in k
        # Still exactly the 4 legitimate objects
        assert len(report.uploaded) == 4

    def test_publish_skips_dotfile_inside_blog_dir(self, tmp_path):
        """``tmp/build/blogs/<id>/.DS_Store`` is not uploaded either (the extension allowlist catches it)."""
        dir_built = _make_built_dir(tmp_path)
        (dir_built / BLOG_ID_A / ".DS_Store").write_bytes(b"\x00")

        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        for u in report.uploaded:
            assert ".DS_Store" not in u.s3_key
        assert len(report.uploaded) == 4

    def test_publish_skips_disallowed_extension(self, tmp_path):
        """Files in a blog dir outside the allowlist, such as ``README.md`` or ``build.log``, are not uploaded."""
        dir_built = _make_built_dir(tmp_path)
        (dir_built / BLOG_ID_A / "README.md").write_text("md", encoding="utf-8")
        (dir_built / BLOG_ID_A / "build.log").write_text("log", encoding="utf-8")

        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        for u in report.uploaded:
            assert not u.s3_key.endswith(".md")
            assert not u.s3_key.endswith(".log")
        assert len(report.uploaded) == 4

    def test_publish_skips_nested_subdir(self, tmp_path):
        """A three-level path such as ``<id>/sub/foo.html`` is outside the output model and ignored."""
        dir_built = _make_built_dir(tmp_path)
        (dir_built / BLOG_ID_A / "sub").mkdir()
        (dir_built / BLOG_ID_A / "sub" / "nested.html").write_text(
            "nested", encoding="utf-8"
        )

        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        for u in report.uploaded:
            assert "/sub/" not in u.s3_key
        assert len(report.uploaded) == 4

    def test_publish_uploads_index_md_only(self, tmp_path):
        """
        ``index.md`` is uploaded by exact name, as ``text/markdown``; every
        other ``.md`` (a ``_plan.md`` planning note, a draft, an upper-case
        variant) stays blocked, because ``.md`` is not an allowed extension.
        """
        dir_built = _make_built_dir(tmp_path)
        raw = "---\nblog_id: xY8kP2mNqR4tWvZ7\n---\n\n# A\n".encode("utf-8")
        (dir_built / BLOG_ID_A / "index.md").write_bytes(raw)
        (dir_built / BLOG_ID_A / "_plan.md").write_text("# plan", encoding="utf-8")
        (dir_built / BLOG_ID_A / "draft.md").write_text("# draft", encoding="utf-8")
        (dir_built / BLOG_ID_B / "INDEX.MD").write_text("# B", encoding="utf-8")

        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        md_key = f"{PREFIX}/{BLOG_ID_A}/index.md"
        md_keys = [k for k in self._list_keys() if k.lower().endswith(".md")]
        assert md_keys == [md_key]
        assert len(report.uploaded) == 5
        [md_item] = [u for u in report.uploaded if u.s3_key == md_key]
        assert md_item.content_type == "text/markdown; charset=utf-8"

        obj = self.s3_client.get_object(Bucket=BUCKET, Key=md_key)
        assert obj["Body"].read() == raw
        assert obj["ContentType"] == "text/markdown; charset=utf-8"

        # delete-orphans sees the same local key set: index.md is no orphan.
        report = delete_r2_orphans(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
        )
        assert report.orphans == []

    def test_publish_content_type_falls_back(self, tmp_path):
        """``.py`` gets the mimetypes guess; an unknown type gets octet-stream."""
        dir_built = _make_built_dir(tmp_path)
        (dir_built / BLOG_ID_A / "example.py").write_text("x = 1\n", encoding="utf-8")
        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
        )
        types = {Path(u.s3_key).name: u.content_type for u in report.uploaded}
        assert types["cover.png"] == "image/png"
        assert types["index.html"] == "text/html; charset=utf-8"
        assert types["example.py"] in ("text/x-python", "application/octet-stream")

    def test_publish_and_delete_default_to_tmp_blogs(self, tmp_path, monkeypatch):
        """Without ``dir_built``, both read ``path_enum.dir_tmp_blogs``."""
        dir_built = _make_built_dir(tmp_path)
        monkeypatch.setattr(path_enum, "dir_tmp_blogs", dir_built)
        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
        )
        assert len(report.uploaded) == 4
        delete_report = delete_r2_orphans(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
        )
        assert delete_report.orphans == []
        assert self._list_keys() == []

    def test_publish_accepts_py_files(self, tmp_path):
        """``.py`` is on the allowlist (for code samples) and is uploaded."""
        dir_built = _make_built_dir(tmp_path)
        (dir_built / BLOG_ID_A / "example.py").write_text(
            "print('hi')\n", encoding="utf-8"
        )

        report = publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        py_keys = [u.s3_key for u in report.uploaded if u.s3_key.endswith(".py")]
        assert py_keys == [f"{PREFIX}/{BLOG_ID_A}/example.py"]

    def test_publish_oversize_file_fails_fast(self, tmp_path):
        """A file over the limit fails fast with ValueError, so multipart never breaks ETag == MD5."""
        dir_built = tmp_path / "blogs" / BLOG_ID_A
        dir_built.mkdir(parents=True)
        (dir_built / "index.html").write_bytes(b"x" * (_MAX_OBJECT_BYTES + 1))

        with pytest.raises(ValueError, match="too large"):
            publish_all_blogs(
                s3_client=self.s3_client,
                bucket=BUCKET,
                prefix=PREFIX,
                domain=DOMAIN,
                dir_built=tmp_path / "blogs",
                real_run=True,
            )

    def test_publish_missing_dir(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            publish_all_blogs(
                s3_client=self.s3_client,
                bucket=BUCKET,
                prefix=PREFIX,
                domain=DOMAIN,
                dir_built=tmp_path / "does-not-exist",
                real_run=False,
            )

    def test_publish_dir_is_file(self, tmp_path):
        not_a_dir = tmp_path / "blogs"
        not_a_dir.write_text("oops")
        with pytest.raises(NotADirectoryError):
            publish_all_blogs(
                s3_client=self.s3_client,
                bucket=BUCKET,
                prefix=PREFIX,
                domain=DOMAIN,
                dir_built=not_a_dir,
                real_run=False,
            )


class TestDeleteOrphans(BaseMockAwsTest):
    use_mock = True

    @classmethod
    def setup_class_post_hook(cls):
        cls.create_s3_bucket(bucket_name=BUCKET)

    def _list_keys(self) -> list[str]:
        resp = self.s3_client.list_objects_v2(Bucket=BUCKET, Prefix=PREFIX)
        return sorted(o["Key"] for o in resp.get("Contents", []))

    def _clear_bucket(self):
        resp = self.s3_client.list_objects_v2(Bucket=BUCKET)
        for obj in resp.get("Contents", []):
            self.s3_client.delete_object(Bucket=BUCKET, Key=obj["Key"])

    def setup_method(self, method):
        self._clear_bucket()

    def test_delete_dry_run_lists_orphans_without_deleting(self, tmp_path):
        """Dry-run (the default): orphans are all reported, nothing is deleted, R2 is untouched."""
        dir_built = _make_built_dir(tmp_path)
        # Upload first, so remote matches local
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        # Add an object that does not exist locally: an orphan
        orphan_key = f"{PREFIX}/old-blog/index.html"
        self.s3_client.put_object(Bucket=BUCKET, Key=orphan_key, Body=b"stale")

        report = delete_r2_orphans(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
        )
        assert isinstance(report, DeleteReport)
        assert report.real_run is False
        assert report.orphans == [orphan_key]
        assert report.deleted == []
        # Nothing was deleted remotely
        assert orphan_key in self._list_keys()

    def test_delete_real_run_actually_deletes(self, tmp_path):
        dir_built = _make_built_dir(tmp_path)
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        orphan_key_1 = f"{PREFIX}/old-blog/index.html"
        orphan_key_2 = f"{PREFIX}/old-blog/cover.webp"
        self.s3_client.put_object(Bucket=BUCKET, Key=orphan_key_1, Body=b"a")
        self.s3_client.put_object(Bucket=BUCKET, Key=orphan_key_2, Body=b"b")

        report = delete_r2_orphans(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        assert report.real_run is True
        assert sorted(report.orphans) == sorted([orphan_key_1, orphan_key_2])
        assert sorted(report.deleted) == sorted([orphan_key_1, orphan_key_2])

        remaining = self._list_keys()
        assert orphan_key_1 not in remaining
        assert orphan_key_2 not in remaining
        # The 4 keys that match local must still be there
        assert len(remaining) == 4

    def test_delete_refuses_when_no_local_index_html(self, tmp_path):
        """Zero local index.html raises BuildArtifactsMissingError, real_run or not."""
        empty_dir = tmp_path / "blogs"
        empty_dir.mkdir()

        with pytest.raises(BuildArtifactsMissingError) as ei:
            delete_r2_orphans(
                s3_client=self.s3_client,
                bucket=BUCKET,
                prefix=PREFIX,
                domain=DOMAIN,
                dir_built=empty_dir,
            )
        assert "🚨" in str(ei.value)
        assert "build" in str(ei.value).lower()

        # real_run=True refuses too
        with pytest.raises(BuildArtifactsMissingError):
            delete_r2_orphans(
                s3_client=self.s3_client,
                bucket=BUCKET,
                prefix=PREFIX,
                domain=DOMAIN,
                dir_built=empty_dir,
                real_run=True,
            )

    def test_delete_refuses_when_only_non_index_files(self, tmp_path):
        """Images but no index.html locally still means the build did not run: refuse."""
        dir_built = tmp_path / "blogs" / BLOG_ID_A
        dir_built.mkdir(parents=True)
        (dir_built / "cover.png").write_bytes(b"img")

        with pytest.raises(BuildArtifactsMissingError):
            delete_r2_orphans(
                s3_client=self.s3_client,
                bucket=BUCKET,
                prefix=PREFIX,
                domain=DOMAIN,
                dir_built=tmp_path / "blogs",
            )

    def test_delete_does_not_touch_other_prefixes(self, tmp_path):
        """delete-orphans looks only inside <prefix>/ and never touches sibling prefixes."""
        dir_built = _make_built_dir(tmp_path)
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )

        sibling_key = f"{PREFIX}-backup/old/index.html"
        unrelated_key = "some-other-area/file.txt"
        self.s3_client.put_object(Bucket=BUCKET, Key=sibling_key, Body=b"s")
        self.s3_client.put_object(Bucket=BUCKET, Key=unrelated_key, Body=b"u")

        report = delete_r2_orphans(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        assert sibling_key not in report.orphans
        assert unrelated_key not in report.orphans

        # Objects under sibling prefixes are all still there
        all_resp = self.s3_client.list_objects_v2(Bucket=BUCKET)
        all_keys = {o["Key"] for o in all_resp.get("Contents", [])}
        assert sibling_key in all_keys
        assert unrelated_key in all_keys

    def test_delete_no_orphans_is_noop(self, tmp_path):
        """When local and remote match, orphans and deleted are both empty."""
        dir_built = _make_built_dir(tmp_path)
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        report = delete_r2_orphans(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        assert report.orphans == []
        assert report.deleted == []


class TestPublishedKeysAreUnguessable(BaseMockAwsTest):
    """
    Core invariant: every key on R2 is ``<prefix>/<blog_id>/<file name>``,
    plus the one shared vendor file ``<prefix>/_vendor/mermaid@<v>/mermaid.min.js``.

    Builds a copy of the repo's own sample content (``blogs/``), with a
    ``_plan.md`` planning note next to every README, and publishes it to the
    moto bucket. No key may hold anything enumerable (a sequence number, a
    title slug, a group / subgroup name), nothing may hang directly under the
    prefix, and the only ``.md`` objects are the ``index.md`` raw copies. The
    vendor file is byte-identical to the packaged mermaid.js, so it carries
    nothing about any post.
    """

    use_mock = True
    bucket = "ubdemo-seed-bucket"
    prefix = "ubdemo-prefix/blogs"

    @classmethod
    def setup_class_post_hook(cls):
        cls.create_s3_bucket(bucket_name=cls.bucket)

    def test_keys(self, tmp_path):
        dir_blogs = tmp_path / "blogs"
        shutil.copytree(path_enum.dir_blogs, dir_blogs)
        readmes = list(dir_blogs.rglob("README.md"))
        assert readmes
        for readme in readmes:
            (readme.parent / "_plan.md").write_text("# plan\n", encoding="utf-8")

        dir_built = tmp_path / "out"
        build_report = build_all_blogs(
            domain=DOMAIN,
            prefix=self.prefix,
            dir_blogs=dir_blogs,
            dir_built=dir_built,
            real_run=True,
            workers=1,
        )
        assert build_report.built
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=self.bucket,
            prefix=self.prefix,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        resp = self.s3_client.list_objects_v2(Bucket=self.bucket)
        keys = [o["Key"] for o in resp.get("Contents", [])]
        assert keys

        source_names = {p.name for p in dir_blogs.rglob("*") if p.is_dir()}

        # The sample content has a diagram, so the vendor file goes up too.
        vendor_key = f"{self.prefix}/{MERMAID_VENDOR_PATH}"
        assert vendor_key in keys
        obj = self.s3_client.get_object(Bucket=self.bucket, Key=vendor_key)
        assert obj["ContentType"] == "application/javascript; charset=utf-8"
        assert obj["CacheControl"] == "public, max-age=31536000, immutable"
        assert obj["Body"].read() == _PACKAGED_MERMAID_JS.read_bytes()
        # Pages keep the default caching: they change on every rebuild.
        some_page = next(k for k in keys if k.endswith("/index.html"))
        page_obj = self.s3_client.get_object(Bucket=self.bucket, Key=some_page)
        assert "CacheControl" not in page_obj
        keys = [k for k in keys if k != vendor_key]

        key_re = re.compile(rf"^{re.escape(self.prefix)}/([^/]+)/([^/]+)$")
        by_id: dict[str, set[str]] = {}
        for key in keys:
            m = key_re.match(key)
            assert m is not None, key
            blog_id, filename = m.group(1), m.group(2)
            assert is_valid_blog_id(blog_id)
            for name in source_names:
                assert name not in key
            # The only markdown on R2 is the raw copy; planning notes stay local.
            assert not filename.startswith("_"), key
            if filename.lower().endswith(".md"):
                assert filename == "index.md", key
            by_id.setdefault(blog_id, set()).add(filename)

        # Every page dir holds both the page and its raw markdown.
        assert set(by_id) == {b.blog_id for b in build_report.built}
        for filenames in by_id.values():
            assert {"index.html", "index.md"} <= filenames

        # index.md goes live as text/markdown, byte-identical to the built one.
        for b in build_report.built:
            obj = self.s3_client.get_object(
                Bucket=self.bucket, Key=f"{self.prefix}/{b.blog_id}/index.md"
            )
            assert obj["ContentType"] == "text/markdown; charset=utf-8"
            body = obj["Body"].read()
            assert body == (b.out_dir / "index.md").read_bytes()
            # The local link line never leaves the machine.
            assert LOCAL_LINK_MARKER in b.md_path.read_text(encoding="utf-8")
            assert LOCAL_LINK_MARKER.encode("utf-8") not in body


class TestBuildGuards(BaseMockAwsTest):
    """publish / delete-orphans refuse a stale build or an unsafe delete."""

    use_mock = True
    bucket = "ubdemo-seed-bucket"

    @classmethod
    def setup_class_post_hook(cls):
        cls.create_s3_bucket(bucket_name=cls.bucket)

    def _site(self, tmp_path, prefix):
        dir_blogs = tmp_path / "blogs"
        shutil.copytree(path_enum.dir_blogs, dir_blogs)
        dir_built = tmp_path / "out"
        kwargs = dict(domain=DOMAIN, prefix=prefix, dir_blogs=dir_blogs)
        build_all_blogs(**kwargs, dir_built=dir_built, real_run=True, workers=1)
        common = dict(
            s3_client=self.s3_client,
            bucket=self.bucket,
            prefix=prefix,
            domain=DOMAIN,
            dir_built=dir_built,
            dir_blogs=dir_blogs,
        )
        return dir_blogs, dir_built, kwargs, common

    def _post(self, dir_blogs: Path) -> Path:
        return next(
            p for p in dir_blogs.rglob("README.md") if p.parent.name[0].isdigit()
        )

    def test_publish_refuses_a_stale_build(self, tmp_path):
        dir_blogs, _, _, common = self._site(tmp_path, "guard-publish")
        publish_all_blogs(**common, real_run=False)
        post = self._post(dir_blogs)
        post.write_text(post.read_text("utf-8") + "\nMore.\n", encoding="utf-8")
        with pytest.raises(StaleBuildError):
            publish_all_blogs(**common, real_run=True)
        with pytest.raises(StaleBuildError):
            delete_r2_orphans(**common)

    def test_delete_refuses_when_the_output_changed_after_the_build(self, tmp_path):
        """A file removed after the build would turn its R2 object into an orphan."""
        _, dir_built, _, common = self._site(tmp_path, "guard-output")
        page_dir = next(
            p for p in dir_built.iterdir() if p.is_dir() and p.name != VENDOR_DIRNAME
        )
        (page_dir / "index.md").unlink()
        with pytest.raises(StaleBuildError, match="missing: 1"):
            delete_r2_orphans(**common)

    def test_delete_refuses_after_a_skipped_page(self, tmp_path):
        dir_blogs, dir_built, kwargs, common = self._site(tmp_path, "guard-skip")
        sg = next(
            p
            for p in dir_blogs.rglob("README.md")
            if p.parent.name.endswith("subgroup")
        )
        text = sg.read_text("utf-8")
        sg.write_text(re.sub(r"blog_id: \S+", "blog_id: bad", text, count=1), "utf-8")
        build_all_blogs(**kwargs, dir_built=dir_built, real_run=True, workers=1)
        with pytest.raises(UnsafeDeleteError, match="skipped"):
            delete_r2_orphans(**common)

    def test_delete_refuses_an_orphan_still_in_a_readme(self, tmp_path):
        dir_blogs, dir_built, kwargs, common = self._site(tmp_path, "guard-kept")
        publish_all_blogs(**common, real_run=True)
        # The post folder moves out of blogs/: its page is no longer built,
        # but the subgroup README's 文章目录 still names it.
        post = self._post(dir_blogs)
        shutil.move(str(post.parent), str(tmp_path / "moved-out"))
        build_all_blogs(**kwargs, dir_built=dir_built, real_run=True, workers=1)
        with pytest.raises(UnsafeDeleteError, match="still appear"):
            delete_r2_orphans(**common)

    def test_draft_takes_a_post_down(self, tmp_path):
        dir_blogs, dir_built, kwargs, common = self._site(tmp_path, "guard-draft")
        publish_all_blogs(**common, real_run=True)
        post = self._post(dir_blogs)
        text = post.read_text("utf-8")
        post.write_text(text.replace("\n---\n", "\ndraft: true\n---\n", 1), "utf-8")
        update_all_subgroups(**kwargs, real_run=True)
        build_all_blogs(**kwargs, dir_built=dir_built, real_run=True, workers=1)
        report = delete_r2_orphans(**common, real_run=True)
        assert report.deleted
        assert all("/" in k for k in report.deleted)

    def test_rotating_the_search_slug_retires_the_old_page(self, tmp_path):
        prefix = "guard-search"
        old, new = (new_blog_id(length=SEARCH_SLUG_LENGTH) for _ in range(2))
        dir_blogs, dir_built, kwargs, common = self._site(tmp_path, prefix)
        build_all_blogs(
            **kwargs, dir_built=dir_built, real_run=True, workers=1, search_slug=old
        )
        report = publish_all_blogs(**common, real_run=True, search_slug=old)
        assert f"{prefix}/{old}/index.html" in [u.s3_key for u in report.uploaded]
        # The config gets a new slug: the old build is stale until rebuilt.
        with pytest.raises(StaleBuildError, match="Search page"):
            publish_all_blogs(**common, search_slug=new)
        with pytest.raises(StaleBuildError, match="Search page"):
            delete_r2_orphans(**common, search_slug=new)
        build_all_blogs(
            **kwargs, dir_built=dir_built, real_run=True, workers=1, search_slug=new
        )
        publish_all_blogs(**common, real_run=True, search_slug=new)
        report = delete_r2_orphans(**common, real_run=True, search_slug=new)
        assert report.deleted == [f"{prefix}/{old}/index.html"]

    def test_publish_uses_the_md5s_the_build_recorded(self, tmp_path, monkeypatch):
        """With a manifest, publish hashes nothing; the output must match it."""
        from cookiecutter_pywf_unlisted_blog_demo import m72_publisher as publisher

        _, dir_built, _, common = self._site(tmp_path, "manifest-md5")

        def no_hashing(path):
            raise AssertionError(f"hashed {path}")

        monkeypatch.setattr(publisher, "_hash_local_file", no_hashing)
        report = publish_all_blogs(**common, real_run=True)
        assert report.uploaded
        for u in report.uploaded:
            obj = self.s3_client.head_object(Bucket=self.bucket, Key=u.s3_key)
            assert (
                obj["ETag"].strip('"')
                == hashlib.md5(u.local_path.read_bytes()).hexdigest()
            )

        page_dir = next(
            p for p in dir_built.iterdir() if p.is_dir() and p.name != VENDOR_DIRNAME
        )
        extra = page_dir / "added-after-build.png"
        extra.write_bytes(b"png")
        with pytest.raises(StaleBuildError, match="not in the manifest: 1, missing: 0"):
            publish_all_blogs(**common)
        extra.unlink()
        (page_dir / "index.md").unlink()
        with pytest.raises(StaleBuildError, match="not in the manifest: 0, missing: 1"):
            publish_all_blogs(**common)

    def test_progress_log_then_sorted_summary_with_slug_masked(self, tmp_path):
        import logging

        from cookiecutter_pywf_unlisted_blog_demo import m72_publisher as publisher

        prefix = "summary-log"
        slug = new_blog_id(length=SEARCH_SLUG_LENGTH)
        _, dir_built, kwargs, common = self._site(tmp_path, prefix)
        build_all_blogs(
            **kwargs, dir_built=dir_built, real_run=True, workers=1, search_slug=slug
        )
        lines: list[str] = []

        class Collect(logging.Handler):
            def emit(self, record):
                lines.append(record.getMessage())

        handler = Collect()
        publisher.logger._logger.addHandler(handler)
        try:
            publish_all_blogs(
                **common, real_run=True, verbose=True, workers=4, search_slug=slug
            )
        finally:
            publisher.logger._logger.removeHandler(handler)
        # Every line masks the slug except the last: the full URL, real run only.
        assert lines[-1] == (
            f"🔎 search page: https://{DOMAIN}/{prefix}/{slug}/index.html"
        )
        lines = lines[:-1]
        text = "\n".join(lines)
        assert slug not in text
        progress = [x for x in lines if x.startswith("  ⬆️  [")]
        summary = lines[next(i for i, x in enumerate(lines) if "📋 Summary" in x) :]
        assert progress and len(progress) == int(
            progress[0].split("/")[1].split("]")[0]
        )
        assert "=====" in summary[0]
        heads = [x for x in summary if "  →  " in x]
        assert heads == sorted(heads)
        assert heads[0].startswith("blogs/")
        assert "<search-page>/" in summary
        # Each changed file: absolute local path and public URL, under its line.
        i = next(i for i, x in enumerate(summary) if "create  index.html" in x)
        assert summary[i + 1].startswith("        📄 /")
        assert summary[i + 1].endswith("/index.html")
        assert summary[i + 2].startswith(f"        🌐 https://{DOMAIN}/{prefix}/")
        assert all(x.startswith(f"  ⬆️  [") and "https://" in x for x in progress)
        assert summary[-1].startswith("🎉 done: 🟢 create=")

        # A dry run never shows it.
        lines.clear()
        publisher.logger._logger.addHandler(handler)
        try:
            publish_all_blogs(**common, verbose=True, search_slug=slug)
        finally:
            publisher.logger._logger.removeHandler(handler)
        assert lines and slug not in "\n".join(lines)

    def test_mask_search_slug(self):
        from cookiecutter_pywf_unlisted_blog_demo.m12_ids import mask_search_slug

        assert (
            mask_search_slug("p/abc/index.html", "abc") == "p/<search-page>/index.html"
        )
        assert mask_search_slug("p/abc/index.html", "") == "p/abc/index.html"

    def test_vendor_folder_is_shared_and_never_an_orphan(self, tmp_path):
        prefix = "guard-vendor"
        _, dir_built, _, common = self._site(tmp_path, prefix)
        # Only the exact vendor path goes up; a stray file there stays local.
        (dir_built / VENDOR_DIRNAME / "stray.js").write_text("x", encoding="utf-8")
        report = publish_all_blogs(**common, real_run=True)
        vendor_keys = [
            u.s3_key for u in report.uploaded if f"/{VENDOR_DIRNAME}/" in u.s3_key
        ]
        assert vendor_keys == [f"{prefix}/{MERMAID_VENDOR_PATH}"]
        # An older mermaid on R2 (pages built before an upgrade) stays.
        old_key = f"{prefix}/{VENDOR_DIRNAME}/mermaid@11.0.0/mermaid.min.js"
        self.s3_client.put_object(Bucket=self.bucket, Key=old_key, Body=b"old")
        report = delete_r2_orphans(**common, real_run=True)
        assert report.orphans == []
        keys = self.s3_client.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
        assert old_key in [o["Key"] for o in keys["Contents"]]


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.m72_publisher",
        preview=False,
    )

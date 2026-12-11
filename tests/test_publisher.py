# -*- coding: utf-8 -*-

"""
单测 ``cookiecutter_pywf_unlisted_blog_demo.publisher`` 的发布与孤儿清理管线.

走 moto 的 :class:`BaseMockAwsTest` 拦截 boto3 调用, 不需要任何 R2 凭据.
策略上每个 test 自己造一份本地 fixture 目录 (``tmp_path``), 调
:func:`publish_all_blogs` / :func:`delete_r2_orphans`, 然后用 mock 的
``s3_client`` 反向断言 R2 上的 key / 内容 / Content-Type.
"""

from cookiecutter_pywf_unlisted_blog_demo.publisher import BuildArtifactsMissingError
from cookiecutter_pywf_unlisted_blog_demo.publisher import DeleteReport
from cookiecutter_pywf_unlisted_blog_demo.publisher import PublishReport
from cookiecutter_pywf_unlisted_blog_demo.publisher import _MAX_OBJECT_BYTES
from cookiecutter_pywf_unlisted_blog_demo.publisher import delete_r2_orphans
from cookiecutter_pywf_unlisted_blog_demo.publisher import publish_all_blogs

import pytest

import hashlib
import re
from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.builder import build_all_blogs
from cookiecutter_pywf_unlisted_blog_demo.paths import path_enum
from cookiecutter_pywf_unlisted_blog_demo.tests.mock_aws import BaseMockAwsTest
from cookiecutter_pywf_unlisted_blog_demo.utils import is_valid_blog_id


BUCKET = "ubdemo-seed-bucket"
PREFIX = "public-blogs"
DOMAIN = "ubdemo-blogs.example.com"
BLOG_ID_A = "xY8kP2mNqR4tWvZ7"
BLOG_ID_B = "9aQ3rB7nT2vXkLpM"


def _make_built_dir(root: Path) -> Path:
    """造一份双博客的本地产物 fixture, 模拟 build 的输出."""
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
        """每个 test 之间清空 bucket, 避免互相污染."""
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

        # ETag == MD5 (单段 PutObject 的硬保证)
        body = b"<html><body>A</body></html>"
        expected_md5 = hashlib.md5(body).hexdigest()
        assert obj["ETag"].strip('"') == expected_md5

        img = self.s3_client.get_object(
            Bucket=BUCKET, Key=f"{PREFIX}/{BLOG_ID_A}/screenshot-1.webp"
        )
        assert img["ContentType"] == "image/webp"

    def test_publish_default_is_dry_run(self, tmp_path):
        """不传 real_run: 默认 dry-run, 远端不应被写入."""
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
        """二次 real-run publish 同一份产物: 全部命中 ETag, 走 skipped 分支."""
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
        """每条 uploaded / skipped 都带 ``s3_url`` 字段, 直接是用户可点击的链接."""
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

        # 第二次跑, skipped 也应该带 s3_url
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
        """新对象 action=create; 已存在但内容不同 action=update."""
        dir_built = _make_built_dir(tmp_path)
        # 先在 R2 端塞一个跟本地不一致的旧版 A/index.html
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
        # A/index.html 是 update (远端存在但内容不同)
        assert actions[old_key] == "update"
        # A/screenshot, B/index, B/cover 是 create
        assert actions[f"{PREFIX}/{BLOG_ID_A}/screenshot-1.webp"] == "create"
        assert actions[f"{PREFIX}/{BLOG_ID_B}/index.html"] == "create"
        assert actions[f"{PREFIX}/{BLOG_ID_B}/cover.png"] == "create"

    def test_publish_uses_single_list_call_not_per_file_head(
        self, tmp_path, monkeypatch
    ):
        """效率不变式: 一整次 publish 只调用一次 ListObjectsV2, 不发 HeadObject."""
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
        """改了一篇博客后, 只重传被改动的那篇相关对象, 其他全 skip."""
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
        """publish 不应删除 R2 上已存在但本地没有的对象 (孤儿清理是独立函数)."""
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
        """``tmp/blogs/.DS_Store`` 这种 root-level 杂项不应被上传."""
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
        # 还是 4 个合法对象, 不多不少
        assert len(report.uploaded) == 4

    def test_publish_skips_dotfile_inside_blog_dir(self, tmp_path):
        """``tmp/blogs/<id>/.DS_Store`` 也不应被上传 (后缀白名单兜底)."""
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
        """blog 目录内出现的 ``README.md`` / ``log.txt`` 等不在白名单的后缀不上传."""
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
        """``<id>/sub/foo.html`` 这种 3 层嵌套不属于产物模型, 忽略."""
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

    def test_publish_accepts_py_files(self, tmp_path):
        """``.py`` 在白名单中 (代码示例预留), 应该被上传."""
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
        """单文件 > 阈值: 立即 ValueError, 防止 multipart 破坏 ETag=MD5 不变式."""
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
        """dry-run (默认): orphans 报告齐全, deleted 为空, R2 未变."""
        dir_built = _make_built_dir(tmp_path)
        # 先上传, 让远端跟本地一致
        publish_all_blogs(
            s3_client=self.s3_client,
            bucket=BUCKET,
            prefix=PREFIX,
            domain=DOMAIN,
            dir_built=dir_built,
            real_run=True,
        )
        # 加一个本地不存在的对象, 成为孤儿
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
        # 远端没被删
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
        # 跟本地一致的 4 个 key 必须依然在
        assert len(remaining) == 4

    def test_delete_refuses_when_no_local_index_html(self, tmp_path):
        """本地 0 个 index.html: 抛 BuildArtifactsMissingError, 不论是否 real_run."""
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

        # real_run=True 也一样拒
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
        """本地有图片但没 index.html: 仍然算 build 没跑完, 拒删."""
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
        """delete-orphans 只看 <prefix>/ 内, 不碰兄弟前缀."""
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

        # 兄弟前缀的对象都还在
        all_resp = self.s3_client.list_objects_v2(Bucket=BUCKET)
        all_keys = {o["Key"] for o in all_resp.get("Contents", [])}
        assert sibling_key in all_keys
        assert unrelated_key in all_keys

    def test_delete_no_orphans_is_noop(self, tmp_path):
        """本地远端完全一致时, orphans 与 deleted 都是空."""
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
    核心不变量: R2 上的每个 key 都是 ``<prefix>/<blog_id>/<文件名>``.

    用仓库自带的示例内容 (``blogs/``) 构建, 再发布到 moto 的 bucket. key 里不能
    出现可枚举的东西: 序号, 标题 slug, group / subgroup 名. prefix 下也不能有
    首页之类直接挂在根上的对象.
    """

    use_mock = True
    bucket = "ubdemo-seed-bucket"
    prefix = "ubdemo-prefix/blogs"

    @classmethod
    def setup_class_post_hook(cls):
        cls.create_s3_bucket(bucket_name=cls.bucket)

    def test_keys(self, tmp_path):
        dir_built = tmp_path / "out"
        build_all_blogs(dir_built=dir_built, real_run=True, workers=1)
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

        source_names = set()
        for p in path_enum.dir_blogs.rglob("*"):
            if p.is_dir():
                source_names.add(p.name)

        key_re = re.compile(rf"^{re.escape(self.prefix)}/([^/]+)/([^/]+)$")
        for key in keys:
            m = key_re.match(key)
            assert m is not None, key
            blog_id, _filename = m.group(1), m.group(2)
            assert is_valid_blog_id(blog_id)
            for name in source_names:
                assert name not in key

        page_ids = {key_re.match(k).group(1) for k in keys if k.endswith("/index.html")}
        assert len(page_ids) == len({key_re.match(k).group(1) for k in keys})


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.publisher",
        preview=False,
    )

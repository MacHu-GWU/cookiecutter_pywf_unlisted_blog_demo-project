---
description: "How m72_publisher.py syncs tmp/build/blogs/ to Cloudflare R2 through the boto3 helpers of m71_r2.py: the MD5 and ETag comparison, single-part uploads, the extension allowlist and the index.md exception, the build manifest guards, the delete-orphans guards, credentials, and how the moto tests mock R2. Read before changing publish or delete-orphans, or when a publisher test fails."
---

# Publisher and R2

---

## 1. Sync model

- `m72_publisher.publish_all_blogs` lists the remote prefix once (`m71_r2.list_remote_etags`, one ListObjectsV2 pass also used by delete-orphans), then for each local file compares `hex(MD5(body))` with the remote ETag and uploads only new or changed files. It never deletes.
- Uploads use `put_object` (`m71_r2.put_object_with_md5`), which is always single-part, so the ETag equals the MD5. `upload_file` would switch to multipart above 8 MB and break the comparison. `_MAX_OBJECT_BYTES` (5 MB) fails fast on anything larger.
- Each upload sends `ContentMD5`, so R2 rejects a corrupted body, and a `Content-Type` from `m71_r2.guess_content_type` (`_EXPLICIT_CONTENT_TYPES`, falling back to `mimetypes`). The local MD5 comes from the build manifest (`BuiltObject.md5`, hashed by the build workers with `m14_files.md5_of_bytes`).
- `_iter_local_files` accepts only `dir_built/<blog_id>/<file>` with an extension in `constants.ALLOWED_PUBLIC_FILE_EXTS`, or named exactly `constants.RAW_MD_FILENAME` (`index.md`). `.md` stays out of the allowlist on purpose, so `_plan.md` or any other note that lands in the output is still never uploaded. Files at the root and nested directories are ignored. This is part of the key invariant (`02-core-invariants.md`).
- `index.md` goes up as `text/markdown; charset=utf-8` (`m71_r2._EXPLICIT_CONTENT_TYPES[".md"]`), so a browser or chatbot reads it as text instead of downloading it. Because delete-orphans compares against the same `_iter_local_files` set, an `index.md` is never treated as an orphan while its page exists.

---

## 2. Delete orphans

- `m72_publisher.delete_r2_orphans` deletes remote objects under the prefix with no local counterpart, in `DeleteObjects` batches of 1000 (`m71_r2.delete_keys`).
- **Guard:** if `dir_built` holds no `index.html`, it raises `BuildArtifactsMissingError`; otherwise an unbuilt tree would mark the whole bucket as orphans. Never weaken this guard.
- **Stale build:** given `dir_blogs` (the CLI always passes it), both `publish_all_blogs` and `delete_r2_orphans` call `m61_build_manifest.check_build_is_fresh`, which raises `StaleBuildError` when `<dir_built>-manifest.json` is missing, records another domain, prefix or search slug, or its source fingerprint no longer matches. The CLI exits 2.
- **Output changed after the build:** `m72_publisher._local_files_from_manifest` raises `StaleBuildError` when `tmp/build/blogs/` holds a publishable file the manifest does not list, or lacks one it lists. Publish runs it to take the MD5s from the manifest; delete-orphans runs the same check (when the manifest lists objects) because a file removed after the build would make its live object look like an orphan. The CLI exits 2 (`tests/test_m72_publisher.py::TestBuildGuards::test_delete_refuses_when_the_output_changed_after_the_build`).
- **Unsafe delete:** given `dir_blogs`, `delete_r2_orphans` raises `UnsafeDeleteError` when the manifest lists skipped pages (their live objects would look like orphans), or when an orphan's `blog_id` still appears in the raw text of a README that is not a draft (front matter, local link line or 文章目录). `draft: true` plus a rebuild is the way to take a post down. The CLI exits 2.
- Upload and delete are separate commands on purpose, so the two risk levels never share a flag.

---

## 3. Credentials and environment

- All six values come from `config.Config.load()`, which reads the env vars in `constants.EnvVarNameEnum`: `ULBLOG_R2_BUCKET_NAME`, `ULBLOG_R2_DOMAIN_NAME`, `ULBLOG_R2_PREFIX_NAME`, `ULBLOG_R2_ACCESS_KEY`, `ULBLOG_R2_SECRET_KEY`, `ULBLOG_R2_ENDPOINT`. There are no `.env` files.
- `mise.toml` `[env]` sets them: non-secret values in place, secrets through `{{ exec(command='uvx --from home-secret-toml hst get <key_path> 2>/dev/null || true') }}`. A secret that cannot be read becomes empty, so mise still loads; `Config.require_r2()` then names it.
- The CLI accepts `--bucket`, `--domain`, `--prefix` as overrides, but no credential arguments, so secrets never reach a command line or shell history. `Config` keeps the three secrets out of its `repr`.
- `cli._build_r2_s3_client(config)` calls `require_r2()` first: even the dry-runs of publish and delete-orphans read the bucket.
- The client uses `region_name="auto"` and the account endpoint.

---

## 4. Tests

- `cookiecutter_pywf_unlisted_blog_demo/tests/mock_aws.py`: `BaseMockAwsTest` starts `moto.mock_aws()` in `setup_class`, exposes `cls.s3_client`, and `create_s3_bucket`. Subclass it and create buckets in `setup_class_post_hook`.
- `tests/test_m71_r2.py` covers the R2 helpers on their own; `tests/test_m72_publisher.py` (`TestPublish`, `TestDeleteOrphans`, `TestPublishedKeysAreUnguessable`, `TestBuildGuards`) covers publish, delete-orphans and their guards.
- moto speaks S3, not R2. It does not model R2's "public buckets cannot be listed" rule, so that rule is a bucket configuration fact, not something the tests can check.
- No test talks to a real bucket. The `*-real-run` publish, all, deploy and delete-orphans tasks change R2 and are run by the user only.

---
description: "Implementation notes of cookiecutter_pywf_unlisted_blog_demo: the renderer pipeline and the generated page header, concurrency in the build (processes) and in publish (threads), the R2 sync model, the delete-orphans guards in code, credentials handling, the moto test setup, and how the ulblog- mise tasks and helper scripts are built. Read before changing the renderer, the page header, the build worker, publish or delete-orphans, a ulblog- task, or when a renderer or publisher test fails."
---

# Implementation Notes

The behaviour these notes implement is specified in the `ulblog-base` skill (`01-pipeline`, `13-r2-operations`, `14-cli-reference`); who may run which task is in `ulblog-base` `01-pipeline` §7.

---

## 1. Renderer

`m54_renderer.render_markdown_to_html(content, title=None, header_html="", head_html="")`:

1. `m21_frontmatter.strip_frontmatter` removes the leading `---` block (found by `find_frontmatter_close`, the same finder the parser uses). The front matter never reaches the HTML directly; its values come back through `header_html`.
2. `_insert_toc_marker` puts `[TOC]` after the H1, or after a blockquote that directly follows the H1 (a leftover of the old metadata blockquote, which no longer exists; a post that opens with a quote gets the TOC below it).
3. Python-Markdown runs with `tables`, `toc` (`toc_depth "2-2"`: H2 only, title `目录`, `slugify_unicode`), and two preprocessors:
   - `_MermaidPreprocessor` (priority 27) stashes ```` ```mermaid ```` blocks as escaped `<pre class="mermaid">`.
   - `_FencedCodePreprocessor` (priority 26, before the built-in `fenced_code` at 25) highlights other fenced blocks with Pygments (`linenos="table"`, class `codehilite`) under a header bar with the language and a Copy button.
4. `header_html` is spliced in right after the first `</h1>` of the converted body (at the top if there is no H1). The TOC therefore sits below the header.
5. The page shell inlines `static/blog.css`, the Pygments `default` style and `static/copy.js`, appends `head_html` inside `<head>` (description, Open Graph tags, the `index.md` alternate link, from `m53_page.render_head_html`), loads mermaid only when the body has a `<pre class="mermaid">` (it is about 3.5 MB), as a classic `<script src="../_vendor/mermaid@<version>/mermaid.min.js">` (`_MERMAID_SRC`, relative to the page, so a domain change needs no rebuild of that tag and a local preview of `tmp/build/blogs/` works) followed by `mermaid.initialize({ startOnLoad: true })`, and adds the robots and referrer meta tags (`constants.ROBOTS_META_CONTENT`, `REFERRER_META_CONTENT`; `02-invariants-and-tests.md`). With no H1 and no `title`, the page title is `constants.DEFAULT_SITE_TITLE`.

### The generated page header

`m66_build_worker.build_one_blog` passes `m53_page.render_page_header_html(spec)` as `header_html` and `m53_page.render_head_html(spec)` as `head_html`. `m53_page.make_page_spec` (called by `m67_builder._classify_blogs`) fills the `PageSpec` in the main process (it is picklable for the worker pool), including `title` from the H1; a front matter field (or H1) that is not VALID becomes `""` and its row is left out.

- `<header class="ub-page-header">` is one card, the page info widget. First a `<ul class="ub-info">` of rows, each `<span class="ub-key">` + `<span class="ub-val">`: 主题 (description), 作者, 发布于, 更新于 (the `PAGE_INFO_LABEL_*` constants; empty values are skipped), the page link (本文链接, or 本系列链接 on a subgroup page), and last the `<li class="ub-ai-reader">` row (badge `AI_READER_BADGE`, label `AI_READER_BLOG_LABEL` or `AI_READER_SUBGROUP_LABEL`, link `AI_READER_LINK_TEXT` opening `spec.ai_reader_url` with `rel="noopener noreferrer"`). Then the chip bar: `ID <blog_id>`, `Copy link`, `Copy raw link`, `Copy share text` as `ub-copy` buttons with `data-copy` (handled by `static/copy.js`), and `raw ↗`, a relative link to `index.md`.
- `Copy share text` carries `render_share_text(spec)`: `# <title>`, a blank line, then `- <label>: <value>` for the text rows and the page link; no AI reader row (by the user's choice: the recipient finds it on the page). The info rows and the share text come from the same `_text_rows`, so they cannot drift. It names only the page itself; `test_share_text_names_only_its_own_page` guards that.
- Button labels are English; the row labels and AI reader text follow the content language and live in `constants.py`.
- `<head>`: `<link rel="alternate" type="text/markdown" href="index.md">` and `<meta name="description">`.
- Styles for `ub-*` classes are in `static/blog.css`. None of this is ever written back to a README; the parser rejects a hand-written AI reader link.

The output is one self-contained file. Images are not rewritten: relative paths work because `m66_build_worker.build_one_blog` copies assets next to `index.html`.

- The fenced-code regexes match only blocks that start at column 0.

---

## 2. Concurrency

- **Build, processes.** `m67_builder.build_all_blogs` renders with a `ProcessPoolExecutor` (`_render_blogs`): Markdown parsing and Pygments are CPU bound and hold the GIL. Each worker runs `m66_build_worker.build_one_blog` on one page: it renders `index.html`, writes `index.md`, copies its assets, and hashes every file it writes (`m14_files.md5_of_bytes`, the R2 ETag); it returns them in `BuiltBlog.objects`. `PageSpec` is made in the main process so the worker gets a picklable argument. The main process collects the records (`_collect_objects`; the process pool's return values are the channel, so no per-worker files), hashes the files it writes itself (`_write_vendor_files` for `_vendor/` mermaid.js, the search page) with `m14_files.hash_file`, and writes them all into the build manifest as `BuiltObject(key, source, blog_id, md5, size)`, sorted by source path.
- **Publish, threads.** `m72_publisher.publish_all_blogs` (`DEFAULT_PUBLISH_WORKERS` threads): stage 1 runs one `m71_r2.list_remote_etags` (ListObjectsV2) in a thread while `_local_files_from_manifest` takes the MD5s from the manifest without reading any file (the output must hold exactly the listed files, else `StaleBuildError`; with no `dir_blogs` there is no manifest and a thread pool hashes with `_hash_local_file` instead); stage 2, in the main thread only, turns each file into a skip / create / update with `_plan_one_file` (content type from `m71_r2.guess_content_type`); stage 3 runs `_put_one_file` (`m71_r2.put_object_with_md5`, with `IMMUTABLE_CACHE_CONTROL` for the vendor file) in a `ThreadPoolExecutor`, logging `⬆️ [i/n] <key>` in completion order. Then `_log_summary` prints, under a `=` ruler, one block per source README in `blogs/` folder order (`<source>  →  <blog_id>/`, then its created / updated files), the vendor file and the search page last, and the counts; unchanged files are only counted. The search slug is masked everywhere (`m12_ids.mask_search_slug`), in the CLI JSON too, with one exception: a real run ends with `🔎 search page: <full URL>` for the user who runs it (agents only run the dry run).
- **Delete-orphans** is single-threaded: one `list_remote_etags`, then `m71_r2.delete_keys` in `DeleteObjects` batches of 1000. Given a manifest, it runs the same `_local_files_from_manifest` output check as publish before computing orphans.
- Pass `workers=1` in tests and when debugging; `tests/test_m72_publisher.py::TestPublish::test_threaded_and_serial_runs_give_the_same_report` keeps the two modes equal.

---

## 3. Publish and R2

- `m72_publisher.publish_all_blogs` lists the remote prefix once (`m71_r2.list_remote_etags`, one ListObjectsV2 pass also used by delete-orphans), then for each local file compares `hex(MD5(body))` with the remote ETag and uploads only new or changed files. It never deletes.
- Uploads use `put_object` (`m71_r2.put_object_with_md5`), which is always single-part, so the ETag equals the MD5. `upload_file` would switch to multipart above 8 MB and break the comparison. `_MAX_OBJECT_BYTES` (5 MB) fails fast on anything larger.
- Each upload sends `ContentMD5`, so R2 rejects a corrupted body, and a `Content-Type` from `m71_r2.guess_content_type` (`_EXPLICIT_CONTENT_TYPES`, falling back to `mimetypes`). The local MD5 comes from the build manifest (`BuiltObject.md5`, hashed by the build workers with `m14_files.md5_of_bytes`).
- `_iter_local_files` accepts only `dir_built/<blog_id>/<file>` with an extension in `constants.ALLOWED_PUBLIC_FILE_EXTS`, or named exactly `constants.RAW_MD_FILENAME` (`index.md`). `.md` stays out of the allowlist on purpose, so `_plan.md` or any other note that lands in the output is still never uploaded. Files at the root and nested directories are ignored. This is part of the key invariant (`02-invariants-and-tests.md`).
- `index.md` goes up as `text/markdown; charset=utf-8` (`m71_r2._EXPLICIT_CONTENT_TYPES[".md"]`), so a browser or chatbot reads it as text instead of downloading it. Because delete-orphans compares against the same `_iter_local_files` set, an `index.md` is never treated as an orphan while its page exists.

### Delete orphans

- `m72_publisher.delete_r2_orphans` deletes remote objects under the prefix with no local counterpart, in `DeleteObjects` batches of 1000 (`m71_r2.delete_keys`).
- **Guard:** if `dir_built` holds no `index.html`, it raises `BuildArtifactsMissingError`; otherwise an unbuilt tree would mark the whole bucket as orphans. Never weaken this guard.
- **Stale build:** given `dir_blogs` (the CLI always passes it), both `publish_all_blogs` and `delete_r2_orphans` call `m61_build_manifest.check_build_is_fresh`, which raises `StaleBuildError` when `<dir_built>-manifest.json` is missing, records another domain, prefix or search slug, or its source fingerprint no longer matches. The CLI exits 2.
- **Output changed after the build:** `m72_publisher._local_files_from_manifest` raises `StaleBuildError` when `tmp/build/blogs/` holds a publishable file the manifest does not list, or lacks one it lists. Publish runs it to take the MD5s from the manifest; delete-orphans runs the same check (when the manifest lists objects) because a file removed after the build would make its live object look like an orphan. The CLI exits 2 (`tests/test_m72_publisher.py::TestBuildGuards::test_delete_refuses_when_the_output_changed_after_the_build`).
- **Unsafe delete:** given `dir_blogs`, `delete_r2_orphans` raises `UnsafeDeleteError` when the manifest lists skipped pages (their live objects would look like orphans), or when an orphan's `blog_id` still appears in the raw text of a README that is not a draft (front matter, local link line or 文章目录). `draft: true` plus a rebuild is the way to take a post down. The CLI exits 2.
- Upload and delete are separate commands on purpose, so the two risk levels never share a flag.

### Credentials

- The CLI accepts `--bucket`, `--domain`, `--prefix` as overrides, but no credential arguments, so secrets never reach a command line or shell history. `Config` keeps the three secrets out of its `repr`.
- `cli._build_r2_s3_client(config)` calls `require_r2()` first: even the dry-runs of publish and delete-orphans read the bucket.
- The client uses `region_name="auto"` and the account endpoint.

### Tests

- `cookiecutter_pywf_unlisted_blog_demo/tests/mock_aws.py`: `BaseMockAwsTest` starts `moto.mock_aws()` in `setup_class`, exposes `cls.s3_client`, and `create_s3_bucket`. Subclass it and create buckets in `setup_class_post_hook`.
- `tests/test_m71_r2.py` covers the R2 helpers on their own; `tests/test_m72_publisher.py` (`TestPublish`, `TestDeleteOrphans`, `TestPublishedKeysAreUnguessable`, `TestBuildGuards`) covers publish, delete-orphans and their guards.
- moto speaks S3, not R2. It does not model R2's "public buckets cannot be listed" rule, so that rule is a bucket configuration fact, not something the tests can check.
- No test talks to a real bucket. The `*-real-run` publish, all, deploy and delete-orphans tasks change R2 and are run by the user only.

---

## 4. The `ulblog-` mise tasks

- Composite tasks chain with `&&`, so a failure stops the chain: `ulblog-check-all`; `ulblog-build` (repair → update-subgroup → build as dry-runs, then check-all); `ulblog-build-real-run` (repair → update-subgroup → check-all → build, check before the build so a failing README stops it); `ulblog-all-real-run` (`ulblog-build-real-run && ulblog-deploy-real-run`, no logic of its own). Deploy and delete-orphans never build (a user decision, 2026-12-11): do not add `depends` between tasks.
- Each task passes `--verbose=True --print-json=False`, for people. Scripts call `.venv/bin/ulblog` directly and parse the JSON on stdout.
- Composite tasks chain with `&&`, so a failure stops the chain: `ulblog-check-all`, `ulblog-build` (repair → update-subgroup → build, each as a dry-run, then check-all) and `ulblog-build-real-run` (repair → update-subgroup → check-all → build, all real; check runs before the build so a failing README stops it).
- `.mise/tasks/check_mermaid.py` (`ulblog-check-mermaid`): runs `.mise/mermaid/validate.mjs` with the real mermaid parser under jsdom. It resolves `mise where npm:mermaid` and `npm:jsdom` and sets `NODE_PATH`, so it needs the `node`, `npm:mermaid` and `npm:jsdom` entries in `mise.toml` `[tools]`, but no `node_modules`. `validate.mjs` is a verbatim copy from upstream (its header names the source); fix bugs upstream and copy down. It scans the whole repo, including git-ignored test output.
- `.mise/tasks/ulblog_stats.py` (`ulblog-stats`): counts blogs and subgroups per group through `api.list_blogs`.

---
name: pypi-cookiecutter_pywf_unlisted_blog_demo
description: "Python library cookiecutter_pywf_unlisted_blog_demo (v0.1.1) and its ulblog CLI: publish markdown blogs (group / subgroup / blog) as unlisted static pages to a public Cloudflare R2 bucket, each under an unguessable 16-character blog_id. Public API: parse_blog, emit_blog, list_blogs, init_blog, repair_blog_ids, update_all_subgroups, render_markdown_to_html, build_all_blogs, check_build_is_fresh, collect_date_problems, sync_local_link, write_llms_txt, publish_all_blogs, delete_r2_orphans, new_blog_id, build_blog_url, build_blog_md_url."
---

# cookiecutter_pywf_unlisted_blog_demo (v0.1.1)

## Purpose

Turns a `blogs/<group>/<subgroup>/<seq>-<slug>/README.md` tree into static pages under `<prefix>/<blog_id>/` in an R2 bucket: `index.html`, `index.md` (the README minus its local link line, for AI readers), and assets. Each subgroup and blog README starts with a YAML front matter (`blog_id`, `description`, `author` for blogs, `created_at`, `updated_at`, optional `draft` for blogs), then the H1 and the body. A `draft: true` post is never built or listed. The public link is always derived from `blog_id` + domain + prefix; the build writes a local-only copy, `🔗 <url> <!-- local-link -->`, right below the H1 of the source (`sync_local_link`) and strips it from everything it publishes. A page links only to itself (a subgroup page lists only its own blogs), there is no index, and every page is `noindex`. The build adds a page info card after the H1 (主题 / 作者 / dates / link rows, copy buttons including `Copy share text`, an "AI 伴读" chatbot deep link whose prompt points at the page's own `index.md`, or at the subgroup's posts). The pipeline is: parse (never raises; every field is a three-state `DocField`) -> repair missing IDs (an INVALID ID is refused, never replaced) -> update subgroup TOCs -> check -> build (also writes a build manifest next to the output) -> publish to R2 -> delete orphans; publish and delete-orphans refuse a stale build. Every batch function that writes defaults to dry-run (`real_run=False`).

## Import

```python
from cookiecutter_pywf_unlisted_blog_demo.api import build_all_blogs
import cookiecutter_pywf_unlisted_blog_demo.api as cookiecutter_pywf_unlisted_blog_demo  # then cookiecutter_pywf_unlisted_blog_demo.build_all_blogs
```

Gotcha: `dir_blogs` / `dir_built` default to `<package parent>/blogs` and `<package parent>/tmp/build/blogs`, which only make sense in a source checkout. From another project, always pass them explicitly.

## Public API

Everything is imported from `api`; the module names below (`mXY_<name>.py`, layered: L1 primitives ... L7 cloud I/O) only say where a name lives.

Constants (`constants.py`):
- `BLOG_ID_CHARSET: str`: 57 chars, base62 minus `0 1 l o O`.
- `BLOG_ID_LENGTH: int = 16`
- `ALLOWED_PUBLIC_FILE_EXTS: frozenset[str]`: `.html .png .jpg .jpeg .webp .svg .py`, the only suffixes published (plus the exact name `index.md`).
- `COPYABLE_SOURCE_EXTS: frozenset[str]`: the above minus `.html`; copied from source dir to build dir.
- `PUBLIC_HTML_SUFFIX = "-viz.html"`: hand-written HTML attachments must end with this to be copied.
- `INDEX_PAGE_TOC_HEADING = "文章目录"`: the subgroup TOC H2, always the last section.
- `FRONTMATTER_DELIMITER = "---"`, `TOC_ENTRY_FORMAT = "- [{title}]({url})"`
- `README_FILENAME = "README.md"`, `INDEX_HTML_FILENAME = "index.html"`, `RAW_MD_FILENAME = "index.md"`: the source file, and the two files the builder writes per page.
- `DEFAULT_SITE_TITLE = "Ubdemo Blog"` (page title when there is no H1), `DEFAULT_AUTHOR = "UbdemoAuthor"` (default `--author` of `ulblog init blog`): the seed values of this template.
- `AI_READER_BASE_URL`: `https://mini-tools.easyscalecloud.com/tools/chatbot-deeplink-fallback#q=`; a body containing it parses as INVALID.
- `MetadataKeyEnum(str, Enum)`: front matter keys in emit order: `blog_id`, `description`, `author` (blog only), `created_at`, `updated_at`, `draft` (blog only, optional, written only when `true`).
- `LOCAL_LINK_MARKER = "<!-- local-link -->"`: ends the local link line.
- `EnvVarNameEnum(str, Enum)`: `r2_bucket_name`, `r2_domain_name`, `r2_prefix_name`, `r2_access_key`, `r2_secret_key`, `r2_endpoint` (values `ULBLOG_R2_*`), plus the optional `search_slug` (`ULBLOG_SEARCH_SLUG`, secret) and `github_repo_url` (`ULBLOG_GITHUB_REPO_URL`).
- `ROBOTS_META_CONTENT = "noindex,nofollow"`, `REFERRER_META_CONTENT = "no-referrer"`: put in every page `<head>`.
- `SEARCH_SLUG_LENGTH = 20`, `SEARCH_KIND_BLOG`, `SEARCH_KIND_SUBGROUP`, `MANIFEST_SUFFIX = "-manifest.json"`, `LLMS_TXT_FILENAME`, `LLMS_FULL_TXT_FILENAME`, `LLMS_TXT_SKILL_NAME`, `VENDOR_DIRNAME`, `MERMAID_VERSION`, `MERMAID_VENDOR_PATH`.
- `logger: BlogLogger` (`logger.py`): shared stderr logger; `.info(msg)`, `.ruler(msg, char="-")`, `.disabled(disable=True)` context manager.

Models (pydantic, `m11_models.py`):
- `FieldStatusEnum(str, Enum)`: `MISSING`, `INVALID`, `VALID`.
- `DocField[V]`: `status`, `raw: str | None`, `value: V | None`, `error: str | None`; properties `is_valid`, `is_missing`, `is_invalid`. `valid_field(value, raw=None) -> DocField`: a VALID field (`raw` defaults to `str(value)`).
- `Link`: `title: str`, `url: str`.
- `BaseMetadata` / `SubGroupMetadata`: `blog_id: DocField[str]`, `description: DocField[str]`, `created_at: DocField[date]`, `updated_at: DocField[date]`. `BlogMetadata`: `+ author: DocField[str]`, `+ draft: DocField[bool]` (absent = VALID `False`), property `is_draft`.
- `BaseProperty` / `GroupProperty` / `BlogProperty`: `h1`, `body`. `SubGroupProperty`: `+ toc: DocField[list[Link]]`.
- `GroupDoc`: `prop`. `SubGroupDoc` / `BlogDoc`: `metadata`, `prop`.
- `all_doc_field_valid(doc) -> bool`, `collect_doc_problems(doc) -> list[str]`: e.g. `"metadata.description: INVALID — empty description"`.
- `PageKindEnum(str, Enum)`: `blog`, `subgroup`.

IDs (`m12_ids.py`):
- `new_blog_id(length=16, charset=BLOG_ID_CHARSET) -> str`: random ID (about 93 bits).
- `is_valid_blog_id(blog_id: Any, length=16) -> bool`
- `is_valid_search_slug(slug) -> bool`, `INVALID_SEARCH_SLUG_MESSAGE: str`, `hash_search_slug(slug) -> str` (SHA-256 hex), `mask_search_slug(text, search_slug) -> str`.
- `find_duplicates(pairs: Iterable[tuple[str, Path]]) -> dict[str, list[Path]]`: ids that appear more than once, each with its paths.

URLs (`m13_urls.py`):
- `build_blog_url(blog_id, domain, prefix, with_index_html=True) -> str`: `https://<domain>/<prefix>/<blog_id>/index.html`.
- `build_blog_md_url(blog_id, domain, prefix) -> str`: `https://<domain>/<prefix>/<blog_id>/index.md`.
- `key_to_url(domain, key) -> str`: `https://<domain>/<key>`. `github_source_url(github_repo_url, source_path) -> str`: `<repo>/blob/HEAD/<path>`, or `""`.

Files (`m14_files.py`):
- `is_valid_group_folder_name(name)`, `is_valid_blog_folder_name(name)`, `is_copyable_asset(path)`: all `-> bool`.
- `md5_of_bytes(data) -> str` (MD5 hex, the R2 ETag), `hash_file(path) -> tuple[str, int]` (MD5 hex, size).

CLI helpers (`m15_cli_args.py`):
- `resolve_group_path(raw) -> Path`, `resolve_subgroup_path(raw) -> Path`, `resolve_blog_path(raw) -> Path`: normalize and validate a path under the repo `blogs/`.
- `normalize_str_list(value) -> list[str] | None`: a fire multi-value argument (str, tuple, list) as a list; empty means `None`.

Front matter, parse, emit, rewrite (`m21_frontmatter.py`, `m22_local_link.py`, `m23_parser.py`, `m24_emitter.py`, `m25_rewrite.py`); emit is the inverse of parse, front matter normalized (key order, quoting), body kept byte for byte:
- `find_frontmatter_close(lines) -> int | None`: index of the closing `---`, searched within `FRONTMATTER_SEARCH_LIMIT = 50` lines; `strip_frontmatter(content) -> str`.
- `parse_group(content: str) -> GroupDoc`, `parse_subgroup(content) -> SubGroupDoc`, `parse_blog(content) -> BlogDoc`: never raise. `frontmatter_error(content) -> str | None`: why the front matter is unreadable; writers skip such files.
- `emit_group(doc: GroupDoc) -> str`, `emit_subgroup(doc: SubGroupDoc) -> str`, `emit_blog(doc: BlogDoc) -> str`
- `GroupRenderData`, `SubGroupRenderData`, `BlogRenderData`: frozen dataclasses, the Jinja template contexts.
- `replace_subgroup_toc(text, toc: list[Link]) -> str`, `replace_blog_id(text, kind: PageKindEnum, blog_id) -> str`: parse, change one field, emit.
- Local link line: `format_local_link_line(url)`, `read_blog_id(text)`, `set_local_link(text, url)`, `strip_local_link(text)` (pure text); `sync_local_link(md_path, domain, prefix, real_run=True) -> bool` (`m65_local_link_sync.py`, writes the file).

Scan (`m31_scanner.py`):
- `list_groups(dir_blogs=None, valid_only=True) -> ListGroupResult`
- `list_subgroups(dir_blogs=None, valid_only=True, groups: list[str] | None = None) -> ListSubGroupResult`
- `list_blogs(dir_blogs=None, valid_only=True, subgroups: list[str] | None = None) -> ListBlogResult`: `subgroups` are `"<group>/<subgroup>"` names.
- `iter_page_readmes(dir_blogs) -> Iterator[tuple[PageKindEnum, Path]]`: every existing subgroup and blog README, in folder order.
- `Group(path, doc)`, `SubGroup(path, doc)`, `Blog(path, doc)`: `*_folder_name` / `full_folder_name` cached properties.
- `ListGroupResult.groups`, `ListSubGroupResult.groups` (`ListSubGroupResultGroup(group, subgroups)`), `ListBlogResult.groups` (`ListBlogResultGroup(group, subgroups)` -> `ListBlogResultSubGroup(subgroup, blogs)`); `.flatten()` gives tuples, `.print()` prints a `<folder> | <H1>` tree.
- `is_valid_group_dir(p)`, `is_valid_blog_dir(p)`: `-> bool`.

Checks (`m41_check.py`, `m42_git_freshness.py`):
- `collect_date_problems(metadata, today=None) -> list[str]` (`updated_at` < `created_at`, or a future date).
- `check_groups(result) -> list[DocCheck]`, `check_subgroups(result, today=None)`, `check_blogs(result, today=None)`: what `ulblog check` reports; `DocCheck(index, path, problems)` per failing README.
- `find_stale_updated_at(dir_blogs) -> list[Path]` (blog READMEs whose body changed vs git `HEAD` while `updated_at` did not).

Config (`config.py`):
- `Config(r2_bucket_name, r2_domain_name, r2_prefix_name, r2_access_key, r2_secret_key, r2_endpoint, search_slug, github_repo_url)`: frozen dataclass, all `str`, default `""`; the three secrets and the slug are left out of `repr`.
- `Config.load(**overrides) -> Config`: reads the `EnvVarNameEnum` env vars; a non-empty override wins; an unknown field raises `TypeError`.
- `Config.require(*fields)`, `require_link()` (domain, prefix), `require_r2()` (all six): raise `ConfigError` (a `ValueError`) naming the missing env vars.

Create (`m62_init.py`), each raises `FileExistsError` if `README.md` exists:
- `init_group(dir_path: Path, h1: str) -> Path`
- `init_subgroup(dir_path, h1, description="") -> Path`, `init_blog(dir_path, h1, author, description="") -> Path`: front matter with a new `blog_id`, today as `created_at` and `updated_at`; empty `description` is written as `""` (INVALID until filled).

Repair and TOC (`m63_repair.py`, `m64_update_subgroup.py`, `m52_toc.py`):
- `repair_blog_ids(dir_blogs=None, real_run=False, verbose=False) -> RepairReport`: assigns IDs to MISSING only, touches nothing else; raises `InvalidBlogIdError(ValueError)` on an INVALID ID and `DuplicateBlogIdError(ValueError)` on duplicates, both before any write.
- `RepairReport(real_run, in_scope, to_update: list[DocUpdate], unreadable: list[Path])`: `.blog_id_generated_count()`. `DocUpdate(path, level: DocLevelEnum, blog_id: FieldChange)`; `FieldChange(old, new)`; `DocLevelEnum` is an alias of `PageKindEnum` (`subgroup`, `blog`).
- `update_all_subgroups(domain, prefix, dir_blogs=None, subgroups=None, real_run=False, verbose=False) -> SubGroupUpdateReport`: regenerates each `## 文章目录`, links from `build_blog_url`.
- `select_toc_blogs(blogs) -> list`: the scanner `Blog`s with VALID `blog_id` and `h1` that are not drafts; shared by the TOC and the subgroup AI reader prompt.
- `build_toc_links(blog_docs, domain, prefix) -> list[Link]`: the 文章目录 entries (page URLs); used by update-subgroup and by the build. `build_toc_articles(blogs, domain, prefix) -> list[Link]`: the same posts as `index.md` URLs, the subgroup AI reader list.
- `SubGroupUpdateReport(real_run, items, unmatched, unreadable)`: `.updated_count`, `.unchanged_count`. `SubGroupUpdateItem(path, blog_count, changed)`.

Render and build (`m51_ai_reader.py`, `m53_page.py`, `m54_renderer.py`, `m56_llms_txt.py`, `m66_build_worker.py`, `m67_builder.py`):
- `render_markdown_to_html(content, title=None, header_html="", head_html="") -> str`: full HTML page, H2-only TOC, Pygments, mermaid (script only when the page has a mermaid block); `header_html` goes right after the first `</h1>`.
- Page header (`m53_page.py`): `PageSpec(kind, blog_id, page_url, md_url, ai_reader_url, title, description, author, created_at, updated_at, toc=None)` (`toc`: a subgroup's 文章目录, rendered at build time), `make_page_spec(kind, blog_id, metadata, h1, domain, prefix, articles=None, toc=None) -> PageSpec`, `render_page_header_html(spec) -> str`, `render_share_text(spec) -> str`, `render_head_html(spec) -> str` (alternate `index.md` link, description, Open Graph `og:title` / `og:description` / `og:type` / `og:url`).
- AI reader (`m51_ai_reader.py`): `build_deeplink(prompt)`, `build_blog_prompt(md_url)`, `build_subgroup_prompt(articles: list[Link])`, `build_blog_ai_reader_url(md_url)`, `build_subgroup_ai_reader_url(articles)`, all `-> str`.
- Local search index (`m56_llms_txt.py`): `write_llms_txt(domain, prefix, dir_blogs, dir_out=None, real_run=True) -> list[Path]` writes `llms.txt` (subgroups) and `llms-full.txt` (subgroups and posts) into `default_dir_llms_txt(dir_blogs)` = `<dir_blogs>/../.claude/skills/ulblog-search/`, never published; `render_llms_txt(subgroups, domain, prefix, full) -> str`. `build_all_blogs` calls it (`dir_llms_txt=`; `BuildReport.llms_txt_updated`).
- `build_one_blog(md_path, spec: PageSpec, dir_built_root) -> BuiltBlog` (`m66_build_worker.py`): writes `index.html`, `index.md`, assets, and hashes each.
- `build_all_blogs(domain, prefix, dir_blogs=None, dir_built=None, workers=None, skip_invalid=True, real_run=False, verbose=False, dir_llms_txt=None, search_slug="", github_repo_url="") -> BuildReport` (`m67_builder.py`): real run wipes `dir_built` first and writes the build manifest (and, with a valid `search_slug`, the private search page `dir_built/<slug>/index.html`, see `m55_search_page.py` in ref/public-api.md); drafts are not built; duplicate IDs raise `ValueError`.
- `BuildReport(built: list[BuiltBlog], skipped: list[SkippedBlog], link_updated, llms_txt_updated, drafts: list[Path], search_entries)`, `BuiltBlog(md_path, blog_id, out_dir, objects)`, `SkippedBlog(md_path, reason)`.

Build manifest (`m61_build_manifest.py`):
- `manifest_path(dir_built) -> Path`: `<dir_built>-manifest.json` (`MANIFEST_SUFFIX`), next to, never inside, the output.
- `BuildManifest(domain, prefix, fingerprint, skipped, drafts, search_slug_sha256, objects: list[BuiltObject])`; `BuiltObject(key, source, blog_id, md5, size)`; `fingerprint_sources(dir_blogs) -> str` (path, size, mtime of every README and copyable asset; `_plan.md` ignored); `write_build_manifest(...) -> Path`; `read_build_manifest(dir_built) -> BuildManifest | None`.
- `check_build_is_fresh(dir_built, dir_blogs, domain, prefix, search_slug="") -> BuildManifest`: raises `StaleBuildError(RuntimeError)` on no manifest, another domain, prefix or search slug, or changed sources.

R2 helpers (`m71_r2.py`), each takes a boto3 S3 client:
- `list_remote_etags(s3_client, bucket, prefix) -> dict[str, str]`: every key under `<prefix>/` with its ETag, in one ListObjectsV2 pass.
- `put_object_with_md5(s3_client, bucket, key, body, md5_hex, content_type, cache_control=None) -> None`: single-part PutObject with `ContentMD5`.
- `delete_keys(s3_client, bucket, keys) -> list[str]`: batches of 1000.
- `guess_content_type(path) -> str` (`index.md` is `text/markdown; charset=utf-8`), `IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"` (the vendored mermaid.js).

Publish (`m72_publisher.py`), takes an authenticated boto3 S3 client pointed at R2:
- `publish_all_blogs(s3_client, bucket, prefix, domain, dir_built=None, real_run=False, verbose=False, dir_blogs=None, workers=16, search_slug="") -> PublishReport`: lists remote ETags once, takes local MD5s from the build manifest, compares in one thread, uploads in a thread pool; upload only, skips objects whose ETag equals local MD5; `index.md` goes up as `text/markdown`, any other `.md` never. Given `dir_blogs`, raises `StaleBuildError` on a stale build or when files were added to or removed from `dir_built` after the build.
- `delete_r2_orphans(s3_client, bucket, prefix, domain, dir_built=None, real_run=False, verbose=False, dir_blogs=None, search_slug="") -> DeleteReport`: raises `BuildArtifactsMissingError` if no local `index.html`; given `dir_blogs`, also `StaleBuildError` (stale build, or output files added or removed after the build, the same check as publish), and `UnsafeDeleteError(RuntimeError)` when the build skipped pages or an orphan's `blog_id` is still in a non-draft README (take a post down with `draft: true`).
- `PublishReport(bucket, prefix, real_run, uploaded: list[PublishedObject], skipped: list[SkippedObject])`, `PublishedObject(local_path, s3_key, s3_url, size, content_type, action)`, `SkippedObject(local_path, s3_key, s3_url, etag)`, `DeleteReport(bucket, prefix, real_run, orphans, deleted)`, `DEFAULT_PUBLISH_WORKERS = 16`.

Recent behaviour changes (from the module split; nothing else changed): `ListGroupResult.print()` (`ulblog list groups`) prints the H1 value instead of the field's repr, and `delete_r2_orphans` with `dir_blogs` now also refuses when files were added to or removed from `dir_built` after the build. `is_valid_h1` and `LINK_FORMAT` were removed.

## CLI

The package installs the `ulblog` command (python-fire), usually `.venv/bin/ulblog`. Run `ulblog` with no arguments to list the subcommands (`ulblog -h` shows almost nothing at the top level; `ulblog <cmd> --help` works). Commands that change files or R2 are dry-run unless given `--real-run`. `ref/cli.md` has every argument.

## More detail

For full API docs see `ref/public-api.md`. For full CLI args see `ref/cli.md`.

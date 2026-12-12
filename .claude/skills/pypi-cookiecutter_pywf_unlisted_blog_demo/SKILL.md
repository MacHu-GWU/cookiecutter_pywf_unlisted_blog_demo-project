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

Constants (`constants.py`, `renderer.py`):
- `BLOG_ID_CHARSET: str`: 57 chars, base62 minus `0 1 l o O`.
- `BLOG_ID_LENGTH: int = 16`
- `ALLOWED_PUBLIC_FILE_EXTS: frozenset[str]`: `.html .png .jpg .jpeg .webp .svg .py`, the only suffixes published (plus the exact name `index.md`).
- `COPYABLE_SOURCE_EXTS: frozenset[str]`: the above minus `.html`; copied from source dir to build dir.
- `PUBLIC_HTML_SUFFIX = "-viz.html"`: hand-written HTML attachments must end with this to be copied.
- `INDEX_PAGE_TOC_HEADING = "文章目录"`: the subgroup TOC H2, always the last section.
- `FRONTMATTER_DELIMITER = "---"`, `LINK_FORMAT = "[{title}]({url})"`, `TOC_ENTRY_FORMAT = "- [{title}]({url})"`
- `INDEX_HTML_FILENAME = "index.html"`, `RAW_MD_FILENAME = "index.md"`: the two files the builder writes per page.
- `AI_READER_BASE_URL`: `https://mini-tools.easyscalecloud.com/tools/chatbot-deeplink-fallback#q=`; a body containing it parses as INVALID.
- `MetadataKeyEnum(str, Enum)`: front matter keys in emit order: `blog_id`, `description`, `author` (blog only), `created_at`, `updated_at`, `draft` (blog only, optional, written only when `true`).
- `LOCAL_LINK_MARKER = "<!-- local-link -->"`: ends the local link line.
- `EnvVarNameEnum(str, Enum)`: `r2_bucket_name`, `r2_domain_name`, `r2_prefix_name`, `r2_access_key`, `r2_secret_key`, `r2_endpoint` (values `ULBLOG_R2_*`), plus the optional `search_slug` (`ULBLOG_SEARCH_SLUG`, secret) and `github_repo_url` (`ULBLOG_GITHUB_REPO_URL`).
- `ROBOTS_META_CONTENT = "noindex,nofollow"`, `REFERRER_META_CONTENT = "no-referrer"`: put in every page `<head>`.
- `logger: BlogLogger`: shared stderr logger; `.info(msg)`, `.ruler(msg, char="-")`, `.disabled(disable=True)` context manager.

Models (pydantic, `models.py`):
- `FieldStatusEnum(str, Enum)`: `MISSING`, `INVALID`, `VALID`.
- `DocField[V]`: `status`, `raw: str | None`, `value: V | None`, `error: str | None`; properties `is_valid`, `is_missing`, `is_invalid`.
- `Link`: `title: str`, `url: str`.
- `BaseMetadata` / `SubGroupMetadata`: `blog_id: DocField[str]`, `description: DocField[str]`, `created_at: DocField[date]`, `updated_at: DocField[date]`. `BlogMetadata`: `+ author: DocField[str]`, `+ draft: DocField[bool]` (absent = VALID `False`), property `is_draft`.
- `BaseProperty` / `GroupProperty` / `BlogProperty`: `h1`, `body`. `SubGroupProperty`: `+ toc: DocField[list[Link]]`.
- `GroupDoc`: `prop`. `SubGroupDoc` / `BlogDoc`: `metadata`, `prop`.

Utilities (`utils.py`):
- `new_blog_id(length=16, charset=BLOG_ID_CHARSET) -> str`: random ID (about 93 bits).
- `is_valid_blog_id(blog_id: Any, length=16) -> bool`
- `build_blog_url(blog_id, domain, prefix, with_index_html=True) -> str`: `https://<domain>/<prefix>/<blog_id>/index.html`.
- `build_blog_md_url(blog_id, domain, prefix) -> str`: `https://<domain>/<prefix>/<blog_id>/index.md`.

Parse and emit (`parser.py`, `emitter.py`); emit is the inverse of parse, front matter normalized (key order, quoting), body kept byte for byte:
- `parse_group(content: str) -> GroupDoc`, `parse_subgroup(content) -> SubGroupDoc`, `parse_blog(content) -> BlogDoc`: never raise. `frontmatter_error(content) -> str | None`: why the front matter is unreadable; writers skip such files.
- `emit_group(doc: GroupDoc) -> str`, `emit_subgroup(doc: SubGroupDoc) -> str`, `emit_blog(doc: BlogDoc) -> str`
- `GroupRenderData`, `SubGroupRenderData`, `BlogRenderData`: frozen dataclasses, the Jinja template contexts.

Scan (`scanner.py`):
- `list_groups(dir_blogs=None, valid_only=True) -> ListGroupResult`
- `list_subgroups(dir_blogs=None, valid_only=True, groups: list[str] | None = None) -> ListSubGroupResult`
- `list_blogs(dir_blogs=None, valid_only=True, subgroups: list[str] | None = None) -> ListBlogResult`: `subgroups` are `"<group>/<subgroup>"` names.
- `Group(path, doc)`, `SubGroup(path, doc)`, `Blog(path, doc)`: `*_folder_name` / `full_folder_name` cached properties.
- `ListGroupResult.groups`, `ListSubGroupResult.groups` (`ListSubGroupResultGroup(group, subgroups)`), `ListBlogResult.groups` (`ListBlogResultGroup(group, subgroups)` -> `ListBlogResultSubGroup(subgroup, blogs)`); `.flatten()` gives tuples, `.print()` prints a tree.
- `all_doc_field_valid(doc) -> bool`, `collect_doc_problems(doc) -> list[str]`: e.g. `"metadata.description: INVALID — empty description"`.
- `is_valid_group_folder_name(name)`, `is_valid_group_dir(p)`, `is_valid_blog_folder_name(name)`, `is_valid_blog_dir(p)`, `is_valid_h1(h1)`: all `-> bool`.
- Dates (`freshness.py`): `collect_date_problems(metadata, today=None) -> list[str]` (`updated_at` < `created_at`, or a future date); `find_stale_updated_at(dir_blogs) -> list[Path]` (blog READMEs whose body changed vs git `HEAD` while `updated_at` did not).

Config (`config.py`):
- `Config(r2_bucket_name, r2_domain_name, r2_prefix_name, r2_access_key, r2_secret_key, r2_endpoint)`: frozen dataclass, all `str`, default `""`; the three secrets are left out of `repr`.
- `Config.load(**overrides) -> Config`: reads the `EnvVarNameEnum` env vars; a non-empty override wins; an unknown field raises `TypeError`.
- `Config.require(*fields)`, `require_link()` (domain, prefix), `require_r2()` (all six): raise `ConfigError` (a `ValueError`) naming the missing env vars.

CLI helpers (`defaults.py`):
- `resolve_group_path(raw) -> Path`, `resolve_subgroup_path(raw) -> Path`, `resolve_blog_path(raw) -> Path`: normalize and validate a path under the repo `blogs/`.

Create (`init.py`), each raises `FileExistsError` if `README.md` exists:
- `init_group(dir_path: Path, h1: str) -> Path`
- `init_subgroup(dir_path, h1, description="") -> Path`, `init_blog(dir_path, h1, author, description="") -> Path`: front matter with a new `blog_id`, today as `created_at` and `updated_at`; empty `description` is written as `""` (INVALID until filled).

Repair and TOC (`repair.py`, `update_subgroup.py`):
- `repair_blog_ids(dir_blogs=None, real_run=False, verbose=False) -> RepairReport`: assigns IDs to MISSING only, touches nothing else; raises `InvalidBlogIdError(ValueError)` on an INVALID ID and `DuplicateBlogIdError(ValueError)` on duplicates, both before any write.
- `RepairReport(real_run, in_scope, to_update: list[DocUpdate], unreadable: list[Path])`: `.blog_id_generated_count()`. `DocUpdate(path, level: DocLevelEnum, blog_id: FieldChange)`; `FieldChange(old, new)`; `DocLevelEnum`: `subgroup`, `blog`.
- `update_all_subgroups(domain, prefix, dir_blogs=None, subgroups=None, real_run=False, verbose=False) -> SubGroupUpdateReport`: regenerates each `## 文章目录`, links from `build_blog_url`.
- `select_toc_blogs(blogs) -> list`: the scanner `Blog`s with VALID `blog_id` and `h1` that are not drafts; shared by the TOC and the subgroup AI reader prompt.
- `build_toc_links(blog_docs, domain, prefix) -> list[Link]`: the 文章目录 entries of those posts; used by update-subgroup and by the build.
- `SubGroupUpdateReport(real_run, items, unmatched, unreadable)`: `.updated_count`, `.unchanged_count`. `SubGroupUpdateItem(path, blog_count, changed)`.

Render and build (`renderer.py`, `builder.py`):
- `strip_frontmatter(content) -> str`, `render_markdown_to_html(content, title=None, header_html="", head_html="") -> str`: full HTML page, H2-only TOC, Pygments, mermaid (script only when the page has a mermaid block); `header_html` goes right after the first `</h1>`.
- Page header (`page.py`): `PageKindEnum` (`blog`, `subgroup`), `PageSpec(kind, blog_id, page_url, md_url, ai_reader_url, title, description, author, created_at, updated_at, toc=None)` (`toc`: a subgroup's 文章目录, rendered at build time), `render_page_header_html(spec) -> str`, `render_share_text(spec) -> str`, `render_head_html(spec) -> str` (alternate `index.md` link, description, Open Graph `og:title` / `og:description` / `og:type` / `og:url`).
- AI reader (`ai_reader.py`): `build_deeplink(prompt)`, `build_blog_prompt(md_url)`, `build_subgroup_prompt(articles: list[Link])`, `build_blog_ai_reader_url(md_url)`, `build_subgroup_ai_reader_url(articles)`, all `-> str`.
- `is_copyable_asset(path: Path) -> bool` (in `utils.py`)
- Local search index (`llms_txt.py`): `write_llms_txt(domain, prefix, dir_blogs, dir_out=None, real_run=True) -> list[Path]` writes `llms.txt` (subgroups) and `llms-full.txt` (subgroups and posts) into `default_dir_llms_txt(dir_blogs)` = `<dir_blogs>/../.claude/skills/ulblog-search/`, never published; `render_llms_txt(subgroups, domain, prefix, full) -> str`; `LLMS_TXT_FILENAME`, `LLMS_FULL_TXT_FILENAME`, `LLMS_TXT_SKILL_NAME`. `build_all_blogs` calls it (`dir_llms_txt=`; `BuildReport.llms_txt_updated`).
- `build_one_blog(md_path, spec: PageSpec, dir_built_root) -> BuiltBlog`: writes `index.html`, `index.md`, assets.
- `build_all_blogs(domain, prefix, dir_blogs=None, dir_built=None, workers=None, skip_invalid=True, real_run=False, verbose=False, dir_llms_txt=None, search_slug="", github_repo_url="") -> BuildReport`: real run wipes `dir_built` first and writes the build manifest (and, with a valid `search_slug`, the private search page `dir_built/<slug>/index.html`, see `search_page.py` in ref/public-api.md); drafts are not built; duplicate IDs raise `ValueError`.
- `BuildReport(built: list[BuiltBlog], skipped: list[SkippedBlog], link_updated, llms_txt_updated, drafts: list[Path])`, `BuiltBlog(md_path, blog_id, out_dir, objects)`, `SkippedBlog(md_path, reason)`.

Build manifest (`build_manifest.py`):
- `manifest_path(dir_built) -> Path`: `<dir_built>-manifest.json` (`MANIFEST_SUFFIX`), next to, never inside, the output.
- `BuildManifest(domain, prefix, fingerprint, skipped, drafts)`; `fingerprint_sources(dir_blogs) -> str` (path, size, mtime of every README and copyable asset; `_plan.md` ignored); `write_build_manifest(...) -> Path`; `read_build_manifest(dir_built) -> BuildManifest | None`.
- `check_build_is_fresh(dir_built, dir_blogs, domain, prefix) -> BuildManifest`: raises `StaleBuildError(RuntimeError)` on no manifest, another domain or prefix, or changed sources.

Publish (`publisher.py`), takes an authenticated boto3 S3 client pointed at R2:
- `publish_all_blogs(s3_client, bucket, prefix, domain, dir_built=None, real_run=False, verbose=False, dir_blogs=None, workers=16) -> PublishReport`: hashes local files and uploads in a thread pool, compares ETags in one thread; upload only, skips objects whose ETag equals local MD5; `index.md` goes up as `text/markdown`, any other `.md` never. Given `dir_blogs`, raises `StaleBuildError` on a stale build.
- `delete_r2_orphans(s3_client, bucket, prefix, domain, dir_built=None, real_run=False, verbose=False, dir_blogs=None) -> DeleteReport`: raises `BuildArtifactsMissingError` if no local `index.html`; given `dir_blogs`, also `StaleBuildError`, and `UnsafeDeleteError(RuntimeError)` when the build skipped pages or an orphan's `blog_id` is still in a non-draft README (take a post down with `draft: true`).
- `PublishReport(bucket, prefix, real_run, uploaded: list[PublishedObject], skipped: list[SkippedObject])`, `PublishedObject(local_path, s3_key, s3_url, size, content_type, action)`, `SkippedObject(local_path, s3_key, s3_url, etag)`, `DeleteReport(bucket, prefix, real_run, orphans, deleted)`.

## CLI

The package installs the `ulblog` command (python-fire), usually `.venv/bin/ulblog`. Run `ulblog` with no arguments to list the subcommands (`ulblog -h` shows almost nothing at the top level; `ulblog <cmd> --help` works). Commands that change files or R2 are dry-run unless given `--real-run`. `ref/cli.md` has every argument.

## More detail

For full API docs see `ref/public-api.md`. For full CLI args see `ref/cli.md`.

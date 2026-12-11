---
name: pypi-cookiecutter_pywf_unlisted_blog_demo
description: "Python library cookiecutter_pywf_unlisted_blog_demo (v0.1.1) and its ubdemo CLI: publish markdown blogs (group / subgroup / blog) as unlisted static pages to a public Cloudflare R2 bucket, each under an unguessable 16-character blog_id. Public API: parse_blog, emit_blog, list_blogs, repair_blog_ids, update_all_subgroups, render_markdown_to_html, build_all_blogs, publish_all_blogs, delete_r2_orphans, new_blog_id, build_blog_url."
---

# cookiecutter_pywf_unlisted_blog_demo (v0.1.1)

## Purpose

Turns a `blogs/<group>/<subgroup>/<seq>-<slug>/README.md` tree into static HTML pages under `<prefix>/<blog_id>/index.html` in an R2 bucket. Each subgroup and blog has a `blog_id` in YAML frontmatter; a page links only to itself (a subgroup page lists only its own blogs), there is no index, and every page is `noindex`. The pipeline is: parse (never raises; every field is a three-state `DocField`) -> repair IDs and links -> update subgroup TOCs -> build HTML -> publish to R2 -> delete orphans. Every batch function that writes defaults to dry-run (`real_run=False`).

## Import

```python
from cookiecutter_pywf_unlisted_blog_demo.api import build_all_blogs
import cookiecutter_pywf_unlisted_blog_demo.api as cookiecutter_pywf_unlisted_blog_demo  # then cookiecutter_pywf_unlisted_blog_demo.build_all_blogs
```

Gotcha: `dir_blogs` / `dir_built` default to `<package parent>/blogs` and `<package parent>/tmp/blogs`, which only make sense in a source checkout. From another project, always pass them explicitly.

## Public API

Constants (`constants.py`, `renderer.py`):
- `BLOG_ID_CHARSET: str`: 57 chars, base62 minus `0 1 l o O`.
- `BLOG_ID_LENGTH: int = 16`
- `ALLOWED_PUBLIC_FILE_EXTS: frozenset[str]`: `.html .png .jpg .jpeg .webp .svg .py`, the only suffixes published.
- `COPYABLE_SOURCE_EXTS: frozenset[str]`: the above minus `.html`; copied from source dir to build dir.
- `PUBLIC_HTML_SUFFIX = "-viz.html"`: hand-written HTML attachments must end with this to be copied.
- `INDEX_PAGE_TOC_HEADING = "文章目录"`: the subgroup TOC H2, always the last section.
- `FRONTMATTER_DELIMITER = "---"`, `QUOTE_FIELD_FORMAT = "> - **{key}**: {value}"`, `LINK_FORMAT = "[{title}]({url})"`, `TOC_ENTRY_FORMAT = "- [{title}]({url})"`
- `MetadataKeyEnum`: `blog_id`. `PropertyKeyEnum`: `topic="主题"`, `author="作者"`, `update_at="更新时间"`, `link="本文链接"`.
- `EnvVarNameEnum(str, Enum)`: `r2_bucket_name="UBDEMO_R2_BUCKET_NAME"`, `r2_domain_name="UBDEMO_R2_DOMAIN_NAME"`, `r2_prefix_name="UBDEMO_R2_PREFIX_NAME"`.
- `ROBOTS_META_CONTENT = "noindex,nofollow"`, `REFERRER_META_CONTENT = "no-referrer"`: put in every page `<head>`.
- `logger: BlogLogger`: shared stderr logger; `.info(msg)`, `.ruler(msg, char="-")`, `.disabled(disable=True)` context manager.

Models (pydantic, `models.py`):
- `FieldStatusEnum(str, Enum)`: `MISSING`, `INVALID`, `VALID`.
- `DocField[V]`: `status`, `raw: str | None`, `value: V | None`, `error: str | None`; properties `is_valid`, `is_missing`, `is_invalid`.
- `Link`: `title: str`, `url: str`.
- `BaseMetadata` / `SubGroupMetadata` / `BlogMetadata`: `blog_id: DocField[str]`.
- `GroupProperty`: `h1`, `body`. `BaseProperty`: `h1`, `topic`, `update_at: DocField[date]`, `link: DocField[Link]`, `body`.
- `SubGroupProperty(BaseProperty)`: `+ toc: DocField[list[Link]]`. `BlogProperty(BaseProperty)`: `+ author`.
- `GroupDoc`: `prop`. `SubGroupDoc` / `BlogDoc`: `metadata`, `prop`.

Utilities (`utils.py`):
- `new_blog_id(length=16, charset=BLOG_ID_CHARSET) -> str`: random ID (about 93 bits).
- `is_valid_blog_id(blog_id: Any, length=16) -> bool`
- `build_blog_url(blog_id, domain, prefix, with_index_html=True) -> str`: `https://<domain>/<prefix>/<blog_id>/index.html`.

Parse and emit (`parser.py`, `emitter.py`); emit is the inverse of parse, body is kept byte for byte:
- `parse_group(content: str) -> GroupDoc`, `parse_subgroup(content) -> SubGroupDoc`, `parse_blog(content) -> BlogDoc`: never raise.
- `emit_group(doc: GroupDoc) -> str`, `emit_subgroup(doc: SubGroupDoc) -> str`, `emit_blog(doc: BlogDoc) -> str`
- `GroupRenderData`, `SubGroupRenderData`, `BlogRenderData`: frozen dataclasses, the Jinja template contexts.

Scan (`scanner.py`):
- `list_groups(dir_blogs=None, valid_only=True) -> ListGroupResult`
- `list_subgroups(dir_blogs=None, valid_only=True, groups: list[str] | None = None) -> ListSubGroupResult`
- `list_blogs(dir_blogs=None, valid_only=True, subgroups: list[str] | None = None) -> ListBlogResult`: `subgroups` are `"<group>/<subgroup>"` names.
- `Group(path, doc)`, `SubGroup(path, doc)`, `Blog(path, doc)`: `*_folder_name` / `full_folder_name` cached properties.
- `ListGroupResult.groups`, `ListSubGroupResult.groups` (`ListSubGroupResultGroup(group, subgroups)`), `ListBlogResult.groups` (`ListBlogResultGroup(group, subgroups)` -> `ListBlogResultSubGroup(subgroup, blogs)`); `.flatten()` gives tuples, `.print()` prints a tree.
- `all_doc_field_valid(doc) -> bool`, `collect_doc_problems(doc) -> list[str]`: e.g. `"prop.topic: MISSING"`.
- `is_valid_group_folder_name(name)`, `is_valid_group_dir(p)`, `is_valid_blog_folder_name(name)`, `is_valid_blog_dir(p)`, `is_valid_h1(h1)`: all `-> bool`.

Config (`config.py`):
- `Config(r2_bucket_name, r2_domain_name, r2_prefix_name, r2_access_key, r2_secret_key, r2_endpoint)`: frozen dataclass, all `str`, default `""`; the three secrets are left out of `repr`.
- `Config.load(**overrides) -> Config`: reads the `EnvVarNameEnum` env vars; a non-empty override wins; an unknown field raises `TypeError`.
- `Config.require(*fields)`, `require_link()` (domain, prefix), `require_r2()` (all six): raise `ConfigError` (a `ValueError`) naming the missing env vars.

CLI helpers (`defaults.py`):
- `resolve_group_path(raw) -> Path`, `resolve_subgroup_path(raw) -> Path`, `resolve_blog_path(raw) -> Path`: normalize and validate a path under the repo `blogs/`.

Create (`init.py`), each raises `FileExistsError` if `README.md` exists:
- `init_group(dir_path: Path, h1: str) -> Path`
- `init_subgroup(dir_path, h1, domain, prefix) -> Path`, `init_blog(dir_path, h1, domain, prefix, author) -> Path`: new `blog_id`, link, today's date.

Repair and TOC (`repair.py`, `update_subgroup.py`):
- `repair_blog_ids(domain, prefix, dir_blogs=None, with_index_html=True, real_run=False, verbose=False) -> RepairReport`: assigns IDs to MISSING/INVALID only, rewrites `本文链接`; raises `DuplicateBlogIdError(ValueError)`.
- `RepairReport(real_run, in_scope, to_update: list[DocUpdate])`: `.blog_id_generated_count()`, `.link_updated_count()`. `DocUpdate(path, level: DocLevelEnum, blog_id: FieldChange | None, link: FieldChange | None)`; `FieldChange(old, new)`; `DocLevelEnum`: `subgroup`, `blog`.
- `update_all_subgroups(dir_blogs=None, subgroups=None, real_run=False, verbose=False) -> SubGroupUpdateReport`: regenerates each `## 文章目录`.
- `SubGroupUpdateReport(real_run, items, unmatched)`: `.updated_count`, `.unchanged_count`. `SubGroupUpdateItem(path, blog_count, changed)`.

Render and build (`renderer.py`, `builder.py`):
- `strip_frontmatter(content) -> str`, `render_markdown_to_html(content, title=None) -> str`: full HTML page, H2-only TOC, Pygments, mermaid.
- `is_copyable_asset(path: Path) -> bool`
- `build_one_blog(md_path, blog_id, dir_built_root) -> BuiltBlog`
- `build_all_blogs(dir_blogs=None, dir_built=None, workers=None, skip_invalid=True, real_run=False, verbose=False) -> BuildReport`: real run wipes `dir_built` first; duplicate IDs raise `ValueError`.
- `BuildReport(built: list[BuiltBlog], skipped: list[SkippedBlog])`, `BuiltBlog(md_path, blog_id, out_dir)`, `SkippedBlog(md_path, reason)`.

Publish (`publisher.py`), takes an authenticated boto3 S3 client pointed at R2:
- `publish_all_blogs(s3_client, bucket, prefix, domain, dir_built=None, real_run=False, verbose=False) -> PublishReport`: upload only, skips objects whose ETag equals local MD5.
- `delete_r2_orphans(s3_client, bucket, prefix, domain, dir_built=None, real_run=False, verbose=False) -> DeleteReport`: raises `BuildArtifactsMissingError` if no local `index.html`.
- `PublishReport(bucket, prefix, real_run, uploaded: list[PublishedObject], skipped: list[SkippedObject])`, `PublishedObject(local_path, s3_key, s3_url, size, content_type, action)`, `SkippedObject(local_path, s3_key, s3_url, etag)`, `DeleteReport(bucket, prefix, real_run, orphans, deleted)`.

## CLI

The package installs the `ubdemo` command (python-fire), usually `.venv/bin/ubdemo`. Run `ubdemo` with no arguments to list the subcommands (`ubdemo -h` shows almost nothing at the top level; `ubdemo <cmd> --help` works). Commands that change files or R2 are dry-run unless given `--real-run`. `ref/cli.md` has every argument.

## More detail

For full API docs see `ref/public-api.md`. For full CLI args see `ref/cli.md`.

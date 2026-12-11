# cookiecutter_pywf_unlisted_blog_demo public API reference (v0.1.1)

Every name below is importable from `cookiecutter_pywf_unlisted_blog_demo.api`. Examples use:

```python
import cookiecutter_pywf_unlisted_blog_demo.api as ub
```

## 0. The content model

```text
blogs/
└── <group>/README.md                     # Group: H1 + body only, never built
    └── <subgroup>/README.md              # SubGroup: frontmatter + H1 + quote + body + "## 文章目录"
        └── <seq>-<slug>/README.md        # Blog: frontmatter + H1 + quote + body, plus assets
```

- Group and subgroup folder names match `[A-Za-z0-9-]+` and do not start with `.`; blog folder names must start with a digit.
- A blog README looks like this (the quote keys are Chinese, from `PropertyKeyEnum`):

  ```markdown
  ---
  blog_id: E3Wq8VmFdVcSgCCU
  ---

  # 测试标题

  > - **主题**: 测试主题
  > - **作者**: UbdemoAuthor
  > - **更新时间**: 2026-05-14
  > - **本文链接**: [https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/E3Wq8VmFdVcSgCCU/index.html](https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/E3Wq8VmFdVcSgCCU/index.html)

  ## 1. 正文
  ```

- A subgroup README has the same head without `作者`, and ends with `## 文章目录` followed by `- [title](url)` lines.
- Both subgroups and blogs are built into `<dir_built>/<blog_id>/index.html`; the build output maps 1:1 to `s3://<bucket>/<prefix>/`.
- **Default paths:** `dir_blogs=None` means `<package parent>/blogs`, `dir_built=None` means `<package parent>/tmp/blogs`. These are right only in a source checkout of this repo; from any other project, pass both explicitly.
- **Dry-run by default:** every function with `real_run` writes nothing unless `real_run=True`. `verbose=True` logs progress to stderr through `logger`.

---

## 1. Constants

| Name | Value | Meaning |
| :--- | :--- | :--- |
| `BLOG_ID_CHARSET` | `"23456789abcdefghijkmnpqrstuvwxyzABCDEFGHIJKLMNPQRSTUVWXYZ"` | 57 chars; base62 without the look-alikes `0 1 l o O` |
| `BLOG_ID_LENGTH` | `16` | About 93.3 bits of entropy |
| `ALLOWED_PUBLIC_FILE_EXTS` | `frozenset({".html", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".py"})` | Strict allowlist of suffixes the publisher uploads |
| `COPYABLE_SOURCE_EXTS` | `ALLOWED_PUBLIC_FILE_EXTS - {".html"}` | Suffixes the builder copies from a blog source dir |
| `PUBLIC_HTML_SUFFIX` | `"-viz.html"` | A hand-written HTML attachment is copied only if its name ends with this; other `.html` files stay local |
| `INDEX_PAGE_TOC_HEADING` | `"文章目录"` | The subgroup TOC H2; always the last section of a subgroup README |
| `FRONTMATTER_DELIMITER` | `"---"` | |
| `QUOTE_FIELD_FORMAT` | `"> - **{key}**: {value}"` | One metadata quote line |
| `LINK_FORMAT` | `"[{title}]({url})"` | |
| `TOC_ENTRY_FORMAT` | `"- [{title}]({url})"` | |
| `ROBOTS_META_CONTENT` | `"noindex,nofollow"` | `<meta name="robots">` on every rendered page |
| `REFERRER_META_CONTENT` | `"no-referrer"` | `<meta name="referrer">`, so the page URL never leaks through `Referer` |

Enums:

- `MetadataKeyEnum(Enum)`: `blog_id = "blog_id"`.
- `PropertyKeyEnum(Enum)`: `topic = "主题"`, `author = "作者"`, `update_at = "更新时间"`, `link = "本文链接"`.
- `EnvVarNameEnum(str, Enum)`: `r2_bucket_name = "UBDEMO_R2_BUCKET_NAME"`, `r2_domain_name = "UBDEMO_R2_DOMAIN_NAME"`, `r2_prefix_name = "UBDEMO_R2_PREFIX_NAME"`.

### `logger`

`logger: BlogLogger`, the package-wide logger. It writes to **stderr** only, so stdout stays clean for JSON results.

- `logger.info(msg: str) -> None`
- `logger.ruler(msg: str, char: str = "-") -> None`: an 80-wide centered title line.
- `logger.disabled(disable: bool = True)`: context manager; mutes output inside the block, no-op when `disable=False`.

---

## 2. Models (`pydantic.BaseModel`)

### `FieldStatusEnum(str, Enum)`

`MISSING = "missing"` (not in the file), `INVALID = "invalid"` (present but bad), `VALID = "valid"`.

### `DocField[ValueType]`

One parsed field. The parser never raises; a bad document comes back with its problems as data.

| Field | Type | Default |
| :--- | :--- | :--- |
| `status` | `FieldStatusEnum` | `MISSING` |
| `raw` | `str \| None` | `None` (original text) |
| `value` | `ValueType \| None` | `None` (meaningful only when VALID) |
| `error` | `str \| None` | `None` (message when INVALID) |

Properties: `is_valid`, `is_missing`, `is_invalid` (all `bool`).

### Other models

| Model | Fields |
| :--- | :--- |
| `Link` | `title: str`, `url: str` |
| `BaseMetadata` | `blog_id: DocField[str]` |
| `SubGroupMetadata(BaseMetadata)`, `BlogMetadata(BaseMetadata)` | same |
| `GroupProperty` | `h1: DocField[str]`, `body: DocField[str]` |
| `BaseProperty` | `h1`, `topic: DocField[str]`, `update_at: DocField[date]`, `link: DocField[Link]`, `body: DocField[str]` |
| `SubGroupProperty(BaseProperty)` | `+ toc: DocField[list[Link]]` |
| `BlogProperty(BaseProperty)` | `+ author: DocField[str]` |
| `GroupDoc` | `prop: GroupProperty` |
| `SubGroupDoc` | `metadata: SubGroupMetadata`, `prop: SubGroupProperty` |
| `BlogDoc` | `metadata: BlogMetadata`, `prop: BlogProperty` |

All fields default to an empty (MISSING) value, so `BlogDoc()` is a valid "nothing found" document.

Validity rules applied by the parser: `blog_id` must pass `is_valid_blog_id`; `h1`, `topic`, `author` must be non-empty; `update_at` must be `YYYY-MM-DD`; `link` must be `[text](http(s)://...)`; `body` is MISSING when empty; `toc` is MISSING without a `## 文章目录` heading, VALID (possibly `[]`) with one.

---

## 3. Utilities

### `new_blog_id(length: int = BLOG_ID_LENGTH, charset: str = BLOG_ID_CHARSET) -> str`

Random ID from `secrets.choice`.

### `is_valid_blog_id(blog_id: Any, length: int = BLOG_ID_LENGTH) -> bool`

`False` for non-strings, wrong length, or any character outside `BLOG_ID_CHARSET`.

```python
assert ub.is_valid_blog_id(ub.new_blog_id()) is True
assert ub.is_valid_blog_id("0" * 16) is False   # '0' is not in the charset
```

### `build_blog_url(blog_id: str, domain: str, prefix: str, with_index_html: bool = True) -> str`

Strips `/` from both ends of `domain` and `prefix`.

```python
ub.build_blog_url("xY8kP2mNqR4tWvZ7", "ubdemo-blogs.example.com", "blogs")
# 'https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/index.html'
ub.build_blog_url("xY8kP2mNqR4tWvZ7", "ubdemo-blogs.example.com", "blogs", with_index_html=False)
# 'https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/'
```

---

## 4. Parse and emit

### `parse_group(content: str) -> GroupDoc`
### `parse_subgroup(content: str) -> SubGroupDoc`
### `parse_blog(content: str) -> BlogDoc`

Parse a README's markdown text. Order: frontmatter (closing `---` searched in the first 30 lines; unclosed means no frontmatter), H1, the `>` quote block (unknown keys ignored, first duplicate wins), then the body. `parse_group` ignores frontmatter and quote. `parse_subgroup` splits the `## 文章目录` section out of the body into `toc`. They never raise.

```python
doc = ub.parse_blog(text)
assert doc.metadata.blog_id.value == "E3Wq8VmFdVcSgCCU"
assert doc.prop.update_at.value == date(2026, 5, 14)
assert doc.prop.link.value == ub.Link(title=url, url=url)
if not ub.all_doc_field_valid(doc):
    print(ub.collect_doc_problems(doc))
```

### `emit_group(doc: GroupDoc) -> str`
### `emit_subgroup(doc: SubGroupDoc) -> str`
### `emit_blog(doc: BlogDoc) -> str`

The inverse of parse: render a Doc back to markdown, always ending with a newline. The head (frontmatter, H1, quote block) is normalized; only VALID quote fields are written, in the order 主题, 作者 (blog only), 更新时间, 本文链接. The body is kept byte for byte. For a subgroup, `toc` VALID writes the `## 文章目录` section (heading only when `[]`), `toc` not VALID omits it.

To change one field, `model_copy` and re-emit:

```python
doc = ub.parse_subgroup(text)
new_toc = ub.DocField(status=ub.FieldStatusEnum.VALID, raw="", value=[ub.Link(title="A", url="https://x/a")])
new_doc = doc.model_copy(update={"prop": doc.prop.model_copy(update={"toc": new_toc})})
text = ub.emit_subgroup(new_doc)
```

### `GroupRenderData`, `SubGroupRenderData`, `BlogRenderData`

Frozen dataclasses passed to the Jinja templates as `data`. Rarely needed directly.

- `GroupRenderData(h1: str, body: str)`
- `SubGroupRenderData(frontmatter_delimiter, metadata_key_blog_id, toc_heading, blog_id, h1, quote_block, body: str, toc: list[Link] | None)`
- `BlogRenderData(frontmatter_delimiter, metadata_key_blog_id, blog_id, h1, quote_block, body: str)`

---

## 5. Scan

### `list_groups(dir_blogs: Path | None = None, valid_only: bool = True) -> ListGroupResult`
### `list_subgroups(dir_blogs: Path | None = None, valid_only: bool = True, groups: list[str] | None = None) -> ListSubGroupResult`
### `list_blogs(dir_blogs: Path | None = None, valid_only: bool = True, subgroups: list[str] | None = None) -> ListBlogResult`

Walk `dir_blogs` in sorted order and parse each README. A missing README gives an all-MISSING doc. `valid_only=True` keeps only items whose every field is VALID (for `list_blogs`, only the blog level is filtered; groups and subgroups always appear as containers). `groups` filters by group folder name; `subgroups` filters by `"<group>/<subgroup>"`. A missing `dir_blogs` returns an empty result.

```python
result = ub.list_blogs(dir_blogs=Path("blogs"), valid_only=False)
for group, subgroup, blog in result.flatten():
    print(blog.full_folder_name, blog.doc.prop.h1.value)
```

Result models (pydantic):

| Model | Fields | Extras |
| :--- | :--- | :--- |
| `Group` | `path: str`, `doc: GroupDoc` | `group_folder_name` |
| `SubGroup` | `path: str`, `doc: SubGroupDoc` | `subgroup_folder_name`, `group_folder_name`, `full_folder_name` (`"<group>/<subgroup>"`) |
| `Blog` | `path: str`, `doc: BlogDoc` | `blog_folder_name`, `subgroup_folder_name`, `group_folder_name`, `full_folder_name` |
| `ListGroupResult` | `groups: list[Group]` | `print()` |
| `ListSubGroupResultGroup` | `group: Group`, `subgroups: list[SubGroup]` | |
| `ListSubGroupResult` | `groups: list[ListSubGroupResultGroup]` | `flatten() -> list[tuple[Group, SubGroup]]`, `print()` |
| `ListBlogResultSubGroup` | `subgroup: SubGroup`, `blogs: list[Blog]` | |
| `ListBlogResultGroup` | `group: Group`, `subgroups: list[ListBlogResultSubGroup]` | |
| `ListBlogResult` | `groups: list[ListBlogResultGroup]` | `flatten() -> list[tuple[Group, SubGroup, Blog]]`, `print()` |

The extras are `cached_property` values derived from `path`.

### Validators

- `all_doc_field_valid(doc: BaseModel) -> bool`: recursively, every `DocField` is VALID.
- `collect_doc_problems(doc: BaseModel) -> list[str]`: the detailed version, such as `"prop.topic: MISSING"` or `"metadata.blog_id: INVALID — not a valid blog_id ..."`.
- `is_valid_group_folder_name(name: str) -> bool`: `[A-Za-z0-9-]+`, not hidden. Also used for subgroups.
- `is_valid_group_dir(p: Path) -> bool`: a directory with a valid group name.
- `is_valid_blog_folder_name(name: str) -> bool`: `[0-9][A-Za-z0-9-]*`.
- `is_valid_blog_dir(p: Path) -> bool`
- `is_valid_h1(h1: str) -> bool`: always `True` for now (a hook for future rules).

---

## 6. Config and path resolution (used by the CLI)

### `Config`

Frozen dataclass with six `str` fields, default `""`: `r2_bucket_name`, `r2_domain_name`, `r2_prefix_name`, `r2_access_key`, `r2_secret_key`, `r2_endpoint`. Field names equal the `EnvVarNameEnum` member names. The three secrets are excluded from `repr`.

- `Config.load(**overrides: str | None) -> Config`: read each `EnvVarNameEnum` variable from `os.environ`; a non-empty override wins, `None` or `""` falls back to the env var. An unknown field name raises `TypeError`. Missing variables become `""`.
- `config.require(*fields: str) -> None`: raise `ConfigError` listing the env var name of each empty field.
- `config.require_link() -> None`: `r2_domain_name` and `r2_prefix_name`, enough to build public links.
- `config.require_r2() -> None`: all six fields, needed to talk to R2.

```python
from cookiecutter_pywf_unlisted_blog_demo.api import Config

config = Config.load(r2_bucket_name="my-bucket")  # other fields from env vars
config.require_r2()
```

### `ConfigError`

`ValueError` subclass raised by `Config.require*`.

### `resolve_group_path(raw: str) -> Path`
### `resolve_subgroup_path(raw: str) -> Path`
### `resolve_blog_path(raw: str) -> Path`

Turn an absolute path, a repo-relative `blogs/...` path, or a path relative to `blogs/` into an absolute path; raise `ValueError` if it is not under the repo `blogs/`, has the wrong depth (1, 2, 3), or has an invalid folder name. Tied to the repo layout; library users rarely need them.

---

## 7. Create READMEs

### `init_group(dir_path: Path, h1: str) -> Path`
### `init_subgroup(dir_path: Path, h1: str, domain: str, prefix: str) -> Path`
### `init_blog(dir_path: Path, h1: str, domain: str, prefix: str, author: str) -> Path`

Write `dir_path/README.md` (creating parent dirs) and return its path. Subgroup and blog get a new `blog_id`, `本文链接` from `build_blog_url`, and today's `更新时间`; a subgroup also gets an empty `## 文章目录`. Raise `FileExistsError` if the README exists.

```python
readme = ub.init_blog(tmp_path / "01-my-blog", h1="My Blog", domain="example.com", prefix="blogs", author="UbdemoAuthor")
doc = ub.parse_blog(readme.read_text(encoding="utf-8"))
assert doc.metadata.blog_id.is_valid
```

---

## 8. Repair IDs and links

### `repair_blog_ids(domain: str, prefix: str, dir_blogs: Path | None = None, with_index_html: bool = True, real_run: bool = False, verbose: bool = False) -> RepairReport`

Scan every subgroup and blog README:

- A VALID `blog_id` is **never changed** (it is part of a published URL). MISSING or INVALID ones get a new unique ID.
- `本文链接` is recomputed with `build_blog_url(final_id, domain, prefix, with_index_html)` and rewritten when it differs.
- Two docs with the same VALID ID raise `DuplicateBlogIdError` before anything is written.
- Raises `FileNotFoundError` if `dir_blogs` does not exist.
- Writes go through `emit_*` (head normalized, body kept), only when `real_run=True`.

```python
report = ub.repair_blog_ids(domain="example.com", prefix="blogs", dir_blogs=blogs)
for upd in report.to_update:
    print(upd.path, upd.level.value, upd.blog_id, upd.link)
print(report.in_scope, report.blog_id_generated_count(), report.link_updated_count())
```

Report types (frozen dataclasses):

- `RepairReport(real_run: bool, in_scope: int, to_update: list[DocUpdate])`; methods `blog_id_generated_count() -> int`, `link_updated_count() -> int`.
- `DocUpdate(path: Path, level: DocLevelEnum, blog_id: FieldChange | None, link: FieldChange | None)`: `None` means unchanged.
- `FieldChange(old: str | None, new: str)`: `old=None` means it was MISSING.
- `DocLevelEnum(str, Enum)`: `subgroup`, `blog`.
- `DuplicateBlogIdError(ValueError)`: the message lists each duplicate ID with its file URIs.

---

## 9. Update subgroup tables of contents

### `update_all_subgroups(dir_blogs: Path | None = None, subgroups: list[str] | None = None, real_run: bool = False, verbose: bool = False) -> SubGroupUpdateReport`

For each subgroup (or only the `"<group>/<subgroup>"` names in `subgroups`), rebuild `## 文章目录` from its blogs in folder order. Blogs without a VALID `h1` and `link` are skipped (run `repair_blog_ids` first). Subgroups without a README are skipped. Writes only when `real_run=True` and the text changed.

```python
report = ub.update_all_subgroups(dir_blogs=blogs, subgroups=["by-topic/sample-roadmap"], real_run=True)
assert report.unmatched == []          # a typo in `subgroups` shows up here, not as an error
print(report.updated_count, report.unchanged_count)
```

- `SubGroupUpdateReport(real_run: bool, items: list[SubGroupUpdateItem], unmatched: list[str] = [])`; properties `updated_count`, `unchanged_count`.
- `SubGroupUpdateItem(path: Path, blog_count: int, changed: bool)`: `path` is the README.

---

## 10. Render

### `strip_frontmatter(content: str) -> str`

Remove a leading `---` ... `---` block.

### `render_markdown_to_html(content: str, title: str | None = None) -> str`

Render markdown (frontmatter allowed) into a standalone HTML5 page: `tables` and `toc` extensions, a TOC of H2 headings only placed after the H1 and its quote block, Pygments highlighting with line numbers and a Copy button for fenced code with a language, and ```` ```mermaid ```` blocks left for mermaid.js (v11 from jsDelivr). The `<head>` carries `ROBOTS_META_CONTENT` and `REFERRER_META_CONTENT`. `title` defaults to the first H1, then `"Ubdemo Blog"`.

```python
html = ub.render_markdown_to_html("# Hello\n\n## Part 1\n\ntext\n")
```

---

## 11. Build

### `is_copyable_asset(path: Path) -> bool`

`True` for a suffix in `COPYABLE_SOURCE_EXTS` (case-insensitive), or an `.html` file whose name ends with `-viz.html`. `index.html` and other `.html` files return `False`.

### `build_one_blog(md_path: Path, blog_id: str, dir_built_root: Path) -> BuiltBlog`

Render one README to `dir_built_root/<blog_id>/index.html` and copy its copyable sibling files. Assumes the caller has validated `blog_id`.

### `build_all_blogs(dir_blogs: Path | None = None, dir_built: Path | None = None, workers: int | None = None, skip_invalid: bool = True, real_run: bool = False, verbose: bool = False) -> BuildReport`

Build every blog and subgroup with a VALID `blog_id` (other fields do not matter). Groups are never built.

- `real_run=True` **deletes `dir_built` first**, then renders; dry-run writes nothing and reports what would be built.
- No VALID `blog_id`: skipped with a reason if `skip_invalid`, else `ValueError`.
- Duplicate `blog_id`: always `ValueError`.
- `workers=None` uses `os.cpu_count()` processes; `1` is serial.

```python
report = ub.build_all_blogs(dir_blogs=Path("blogs"), dir_built=tmp_path / "out", workers=1, real_run=True)
for b in report.built:
    assert (b.out_dir / "index.html").is_file()
for s in report.skipped:
    print(s.md_path, s.reason)
```

- `BuildReport(built: list[BuiltBlog], skipped: list[SkippedBlog])`
- `BuiltBlog(md_path: Path, blog_id: str, out_dir: Path)`
- `SkippedBlog(md_path: Path, reason: str)`

---

## 12. Publish to R2

Both functions take an authenticated boto3 S3 client for R2:

```python
import boto3
s3_client = boto3.client("s3", aws_access_key_id=..., aws_secret_access_key=..., endpoint_url="https://<account_id>.r2.cloudflarestorage.com", region_name="auto")
```

Only files at exactly `dir_built/<blog_id>/<file>` with a suffix in `ALLOWED_PUBLIC_FILE_EXTS` count; root-level files, nested dirs, and dotfiles are ignored. The key is `<prefix>/<blog_id>/<file>` (`prefix` stripped of `/`). Both raise `FileNotFoundError` / `NotADirectoryError` for a bad `dir_built`. `domain` only affects the URLs in logs and reports.

### `publish_all_blogs(s3_client, bucket: str, prefix: str, domain: str, dir_built: Path | None = None, real_run: bool = False, verbose: bool = False) -> PublishReport`

One `ListObjectsV2` pass collects remote ETags; an object whose ETag equals the local MD5 is skipped, otherwise it is `create` (absent) or `update` (different). With `real_run=True`, uploads with `PutObject` plus `ContentType` and `ContentMD5`. **Never deletes.** Raises `ValueError` for a file over 5 MB (single-part upload keeps ETag equal to MD5).

```python
report = ub.publish_all_blogs(s3_client=s3_client, bucket="my-bucket", prefix="public-blogs", domain="blogs.example.com", dir_built=dir_built, real_run=True)
for u in report.uploaded:
    print(u.action, u.s3_url, u.content_type)
```

### `delete_r2_orphans(s3_client, bucket: str, prefix: str, domain: str, dir_built: Path | None = None, real_run: bool = False, verbose: bool = False) -> DeleteReport`

Orphans are keys under `<prefix>/` on R2 with no local counterpart; `real_run=True` deletes them in batches of 1000. If `dir_built` has no `index.html` at all, raises `BuildArtifactsMissingError` instead of treating the whole bucket as orphans.

Report types (frozen dataclasses):

- `PublishReport(bucket: str, prefix: str, real_run: bool, uploaded: list[PublishedObject], skipped: list[SkippedObject])`
- `PublishedObject(local_path: Path, s3_key: str, s3_url: str, size: int, content_type: str, action: str)`: `action` is `"create"` or `"update"`.
- `SkippedObject(local_path: Path, s3_key: str, s3_url: str, etag: str)`
- `DeleteReport(bucket: str, prefix: str, real_run: bool, orphans: list[str], deleted: list[str])`
- `BuildArtifactsMissingError(RuntimeError)`

---

## 13. Full pipeline

```python
from pathlib import Path
import cookiecutter_pywf_unlisted_blog_demo.api as ub

blogs, out = Path("blogs"), Path("tmp/blogs")
ub.repair_blog_ids(domain=domain, prefix=prefix, dir_blogs=blogs, real_run=True)
ub.update_all_subgroups(dir_blogs=blogs, real_run=True)
ub.build_all_blogs(dir_blogs=blogs, dir_built=out, real_run=True)
ub.publish_all_blogs(s3_client=s3_client, bucket=bucket, prefix=prefix, domain=domain, dir_built=out, real_run=True)
ub.delete_r2_orphans(s3_client=s3_client, bucket=bucket, prefix=prefix, domain=domain, dir_built=out)  # dry-run: review report.orphans first
```

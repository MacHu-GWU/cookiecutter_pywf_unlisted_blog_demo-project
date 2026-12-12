# cookiecutter_pywf_unlisted_blog_demo public API reference (v0.1.1)

Every name below is importable from `cookiecutter_pywf_unlisted_blog_demo.api`; import from there only. The package is split into layered modules `mXY_<name>.py` (X = layer: 1 primitives, 2 document text, 3 local read, 4 checks, 5 page artifacts, 6 local write pipeline, 7 cloud I/O); a section names the module only to say where a thing lives. Examples use:

```python
import cookiecutter_pywf_unlisted_blog_demo.api as ub
```

## 0. The content model

```text
blogs/
└── <group>/README.md                     # Group: H1 + body only, never built
    └── <subgroup>/README.md              # SubGroup: front matter + H1 + body + "## 文章目录"
        └── <seq>-<slug>/README.md        # Blog: front matter + H1 + body, plus assets
```

- Group and subgroup folder names match `[A-Za-z0-9-]+` and do not start with `.`; blog folder names must start with a digit.
- A blog README looks like this. All structured fields live in the YAML front matter, keys in `MetadataKeyEnum` order; the markdown after the H1 is only the author's body:

  ```markdown
  ---
  blog_id: E3Wq8VmFdVcSgCCU
  description: "一两句话: 这篇讲什么."
  author: "UbdemoAuthor"
  created_at: "2026-05-14"
  updated_at: "2026-05-14"
  ---

  # 测试标题

  ## 1. 正文
  ```

- A subgroup README has the same front matter without `author`, and ends with `## 文章目录` followed by `- [title](url)` lines. A group README is H1 + body, no front matter.
- The public link is always computed as `build_blog_url(blog_id, domain, prefix)` by `update_all_subgroups` (TOC entries) and `build_all_blogs` (page header, AI reader prompts). A local-only copy, the local link line `🔗 <url> <!-- local-link -->` (`LOCAL_LINK_MARKER`), is written right below the H1 of each source README by `build_all_blogs` through `sync_local_link`, and stripped from `index.html` and `index.md`; nothing reads it back.
- Local link line (`m22_local_link.py`, pure text): `format_local_link_line(url) -> str`; `read_blog_id(text) -> str | None` (the VALID `blog_id` of a README, else `None`); `set_local_link(text, url) -> str` (exactly one local link line right below the H1, one blank line on each side, other local link lines dropped; text returned as is without an H1); `strip_local_link(text) -> str` (removes every local link line and one neighbouring blank line, undoing `set_local_link`). `sync_local_link(md_path, domain, prefix, real_run=True) -> bool` (`m65_local_link_sync.py`: apply it to one file from its own `blog_id`; `True` when it changed or would change; a file without a VALID `blog_id` is left alone).
- `BuildReport.link_updated: list[Path]`: READMEs whose local link line the build changed (or would, on a dry run).
- An optional blog-only key `draft: true` keeps a post unpublished: it still gets a `blog_id` and is checked, but it is not built, gets no local link line, and is left out of the 文章目录, the subgroup AI reader prompt and `llms.txt`. Absent means not a draft; the emitter writes the key only when it is `true`.
- Both subgroups and blogs are built into `<dir_built>/<blog_id>/index.html` plus `index.md` (the README minus its local link line; for a subgroup, with `## 文章目录` regenerated at build time, so it can differ from the README) plus assets; the build output maps 1:1 to `s3://<bucket>/<prefix>/`. A real build also writes `<dir_built>-manifest.json` next to (never inside) `dir_built`.
- A body containing a hand-written AI reader link (`AI_READER_BASE_URL`) parses as INVALID: the build adds that link.
- **Default paths:** `dir_blogs=None` means `<package parent>/blogs`, `dir_built=None` means `<package parent>/tmp/build/blogs`. These are right only in a source checkout of this repo; from any other project, pass both explicitly.
- **Dry-run by default:** every function with `real_run` writes nothing unless `real_run=True`. `verbose=True` logs progress to stderr through `logger`.

---

## 1. Constants

| Name | Value | Meaning |
| :--- | :--- | :--- |
| `BLOG_ID_CHARSET` | `"23456789abcdefghijkmnpqrstuvwxyzABCDEFGHIJKLMNPQRSTUVWXYZ"` | 57 chars; base62 without the look-alikes `0 1 l o O` |
| `BLOG_ID_LENGTH` | `16` | About 93.3 bits of entropy |
| `ALLOWED_PUBLIC_FILE_EXTS` | `frozenset({".html", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".py"})` | Strict allowlist of suffixes the publisher uploads (plus the exact name `RAW_MD_FILENAME`) |
| `COPYABLE_SOURCE_EXTS` | `ALLOWED_PUBLIC_FILE_EXTS - {".html"}` | Suffixes the builder copies from a blog source dir |
| `PUBLIC_HTML_SUFFIX` | `"-viz.html"` | A hand-written HTML attachment is copied only if its name ends with this; other `.html` files stay local |
| `INDEX_PAGE_TOC_HEADING` | `"文章目录"` | The subgroup TOC H2; always the last section of a subgroup README |
| `FRONTMATTER_DELIMITER` | `"---"` | |
| `TOC_ENTRY_FORMAT` | `"- [{title}]({url})"` | |
| `README_FILENAME` | `"README.md"` | The source file of every group, subgroup and blog |
| `INDEX_HTML_FILENAME` | `"index.html"` | The rendered page in each `<blog_id>/` |
| `RAW_MD_FILENAME` | `"index.md"` | The source README minus its local link line (a subgroup's 文章目录 regenerated), published next to `index.html`; the only `.md` ever published |
| `VENDOR_DIRNAME` | `"_vendor"` | The one top-level folder beside the `<blog_id>/` dirs, for third-party files shared by every page; never an orphan |
| `MERMAID_VERSION` | `"11.16.1"` | Version of the packaged `static/mermaid.min.js`; equals the `npm:mermaid` pin in `mise.toml` |
| `MERMAID_VENDOR_PATH` | `"_vendor/mermaid@11.16.1/mermaid.min.js"` | Where the build writes mermaid.js (relative to the build root and the R2 prefix); a page with a diagram loads `../` + this |
| `AI_READER_BASE_URL` | `"https://mini-tools.easyscalecloud.com/tools/chatbot-deeplink-fallback#q="` | Prefix of every AI reader deep link; the prompt follows, URL-encoded |
| `ROBOTS_META_CONTENT` | `"noindex,nofollow"` | `<meta name="robots">` on every rendered page |
| `REFERRER_META_CONTENT` | `"no-referrer"` | `<meta name="referrer">`, so the page URL never leaks through `Referer` |
| `LOCAL_LINK_MARKER` | `"<!-- local-link -->"` | Ends the local link line |
| `DEFAULT_SITE_TITLE` | `"Ubdemo Blog"` | Page `<title>` when there is no H1 and no `title`; a seed value of this template |
| `DEFAULT_AUTHOR` | `"UbdemoAuthor"` | Default `--author` of `ulblog init blog`; a seed value of this template |
| `SEARCH_SLUG_LENGTH` | `20` | Length of the private search page slug |
| `SEARCH_KIND_BLOG`, `SEARCH_KIND_SUBGROUP` | `"blog"`, `"subgroup"` | `SearchEntry.kind` values |
| `MANIFEST_SUFFIX` | `"-manifest.json"` | The build manifest is `<dir_built>` + this |
| `LLMS_TXT_FILENAME`, `LLMS_FULL_TXT_FILENAME`, `LLMS_TXT_SKILL_NAME` | `"llms.txt"`, `"llms-full.txt"`, `"ulblog-search"` | The local search index and the skill folder it goes in |

Enums:

- `MetadataKeyEnum(str, Enum)`: the front matter keys in the order the emitter writes them: `blog_id`, `description`, `author` (blog only), `created_at`, `updated_at`, `draft` (blog only, optional, written only when `true`).
- `EnvVarNameEnum(str, Enum)`: `r2_bucket_name = "ULBLOG_R2_BUCKET_NAME"`, `r2_domain_name = "ULBLOG_R2_DOMAIN_NAME"`, `r2_prefix_name = "ULBLOG_R2_PREFIX_NAME"`, `r2_access_key = "ULBLOG_R2_ACCESS_KEY"`, `r2_secret_key = "ULBLOG_R2_SECRET_KEY"`, `r2_endpoint = "ULBLOG_R2_ENDPOINT"`, and the optional `search_slug = "ULBLOG_SEARCH_SLUG"` (secret; keep it in `mise.local.toml`) and `github_repo_url = "ULBLOG_GITHUB_REPO_URL"`.

### `logger`

`logger: BlogLogger` (`logger.py`), the package-wide logger. It writes to **stderr** only, so stdout stays clean for JSON results.

- `logger.info(msg: str) -> None`
- `logger.ruler(msg: str, char: str = "-") -> None`: an 80-wide centered title line.
- `logger.disabled(disable: bool = True)`: context manager; mutes output inside the block, no-op when `disable=False`.

---

## 2. Models (`pydantic.BaseModel`, `m11_models.py`)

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
| `BaseMetadata` | `blog_id: DocField[str]`, `description: DocField[str]`, `created_at: DocField[date]`, `updated_at: DocField[date]` |
| `SubGroupMetadata(BaseMetadata)` | same |
| `BlogMetadata(BaseMetadata)` | `+ author: DocField[str]`, `+ draft: DocField[bool]` (default VALID `False`); property `is_draft -> bool` (`True` only for a VALID `draft: true`) |
| `BaseProperty` | `h1: DocField[str]`, `body: DocField[str]` |
| `GroupProperty(BaseProperty)`, `BlogProperty(BaseProperty)` | same |
| `SubGroupProperty(BaseProperty)` | `+ toc: DocField[list[Link]]` |
| `GroupDoc` | `prop: GroupProperty` |
| `SubGroupDoc` | `metadata: SubGroupMetadata`, `prop: SubGroupProperty` |
| `BlogDoc` | `metadata: BlogMetadata`, `prop: BlogProperty` |

All fields default to an empty (MISSING) value, so `BlogDoc()` is a valid "nothing found" document.

Helpers in the same module:

- `valid_field(value: Any, raw: str | None = None) -> DocField`: a VALID field holding `value`, as the write-back tools set one; `raw` defaults to `str(value)`.
- `all_doc_field_valid(doc: BaseModel) -> bool`, `collect_doc_problems(doc: BaseModel) -> list[str]`: see "Validators" in section 5.
- `PageKindEnum(str, Enum)`: `blog`, `subgroup`, the two kinds of published page.

Validity rules applied by the parser: `blog_id` must pass `is_valid_blog_id` (an all-digit ID that YAML loads as an int is compared as text); `h1`, `description`, `author` must be non-empty strings (`description: ""` is INVALID); `created_at` / `updated_at` must be `YYYY-MM-DD`, quoted or not, with no time part; `body` is MISSING when empty and INVALID when it contains `AI_READER_BASE_URL` (the value is kept, so a write-back does not lose it); `toc` is MISSING without a `## 文章目录` heading, VALID (possibly `[]`) with one; `draft` is VALID `False` when absent, VALID for a YAML boolean, INVALID otherwise (e.g. `"yes"`). A front matter block that is not a YAML mapping makes every metadata field INVALID with the YAML error.

---

## 3. Utilities

### IDs (`m12_ids.py`)

### `new_blog_id(length: int = BLOG_ID_LENGTH, charset: str = BLOG_ID_CHARSET) -> str`

Random ID from `secrets.choice`.

### `is_valid_blog_id(blog_id: Any, length: int = BLOG_ID_LENGTH) -> bool`

`False` for non-strings, wrong length, or any character outside `BLOG_ID_CHARSET`.

```python
assert ub.is_valid_blog_id(ub.new_blog_id()) is True
assert ub.is_valid_blog_id("0" * 16) is False   # '0' is not in the charset
```

### More IDs

- `is_valid_search_slug(slug: str) -> bool`: exactly `SEARCH_SLUG_LENGTH` (20) characters of `BLOG_ID_CHARSET`, so never a valid `blog_id`. `INVALID_SEARCH_SLUG_MESSAGE: str` is the error text for a bad slug (it never shows the slug).
- `hash_search_slug(search_slug: str) -> str`: SHA-256 hex, what the build manifest stores. `mask_search_slug(text: str, search_slug: str) -> str`: `text` with the slug replaced by `<search-page>`.
- `find_duplicates(pairs: Iterable[tuple[str, Path]]) -> dict[str, list[Path]]`: the ids that appear more than once, each with its paths in input order; `{}` when all are unique. Repair and the build use it.

### URLs (`m13_urls.py`)

### `build_blog_url(blog_id: str, domain: str, prefix: str, with_index_html: bool = True) -> str`

Strips `/` from both ends of `domain` and `prefix`.

```python
ub.build_blog_url("xY8kP2mNqR4tWvZ7", "ubdemo-blogs.example.com", "blogs")
# 'https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/index.html'
ub.build_blog_url("xY8kP2mNqR4tWvZ7", "ubdemo-blogs.example.com", "blogs", with_index_html=False)
# 'https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/'
```

### `build_blog_md_url(blog_id: str, domain: str, prefix: str) -> str`

The public URL of a page's raw markdown, `https://<domain>/<prefix>/<blog_id>/index.md`.

```python
ub.build_blog_md_url("xY8kP2mNqR4tWvZ7", "ubdemo-blogs.example.com", "blogs")
# 'https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/index.md'
```

### `key_to_url(domain: str, key: str) -> str`

`https://<domain>/<key>`: the public URL of an R2 key (used in publish logs and reports).

### `github_source_url(github_repo_url: str, source_path: str) -> str`

`<github_repo_url>/blob/HEAD/<source_path>`, or `""` when `github_repo_url` is empty (the search page's source links).

### Files (`m14_files.py`)

- `is_valid_group_folder_name(name: str) -> bool`, `is_valid_blog_folder_name(name: str) -> bool`: see "Validators" in section 5.
- `is_copyable_asset(path: Path) -> bool`: see section 11.
- `md5_of_bytes(data: bytes) -> str`: MD5 hex, what R2 returns as the ETag of a single-part upload.
- `hash_file(path: Path) -> tuple[str, int]`: `(md5 hex, size)` of one file.

---

## 4. Front matter, parse, emit, rewrite

### `find_frontmatter_close(lines: list[str]) -> int | None`

`m21_frontmatter.py`. The index of the closing `---` in `lines` (from `splitlines`, with or without line endings), or `None` when the first line is not `---` or no closing line comes within `FRONTMATTER_SEARCH_LIMIT` (`50`) lines. The parser, the local link line functions and `strip_frontmatter` share it, so they agree on where the body starts.

### `strip_frontmatter(content: str) -> str`

`m21_frontmatter.py`. `content` without its front matter block and the whitespace after it; unchanged when it has none.


### `parse_group(content: str) -> GroupDoc`
### `parse_subgroup(content: str) -> SubGroupDoc`
### `parse_blog(content: str) -> BlogDoc`

`m23_parser.py`. Parse a README's markdown text. Order: YAML front matter (`yaml.safe_load`; closing `---` searched in the first `FRONTMATTER_SEARCH_LIMIT` = 50 lines; unclosed means no front matter), H1, then the body byte for byte. Unknown front matter keys are ignored. `parse_group` skips any front matter. `parse_subgroup` splits the `## 文章目录` section out of the body into `toc`. They never raise.

`frontmatter_error(content: str) -> str | None`: why the front matter cannot be read (not a YAML mapping), or `None`. A writer must skip such a file: re-emitting it would drop the author's fields.

```python
doc = ub.parse_blog(text)
assert doc.metadata.blog_id.value == "E3Wq8VmFdVcSgCCU"
assert doc.metadata.created_at.value == date(2026, 5, 14)
print(doc.metadata.description.value, doc.metadata.author.value)
if not ub.all_doc_field_valid(doc):
    print(ub.collect_doc_problems(doc))
```

### `emit_group(doc: GroupDoc) -> str`
### `emit_subgroup(doc: SubGroupDoc) -> str`
### `emit_blog(doc: BlogDoc) -> str`

`m24_emitter.py`. The inverse of parse: render a Doc back to markdown, always ending with a newline. The front matter is normalized: keys in `MetadataKeyEnum` order, `blog_id` bare, text and dates double-quoted (JSON string syntax). A VALID field is written canonically; an INVALID one is written back as its quoted `raw` text, so nothing the author typed is lost; a MISSING one is left out, except `blog_id`, which is always written (`blog_id:` when empty). The body is kept byte for byte. For a subgroup, `toc` VALID writes the `## 文章目录` section (heading only when `[]`), `toc` not VALID omits it.

To change one field, `model_copy` and re-emit (`replace_subgroup_toc` and `replace_blog_id` below do exactly this):

```python
doc = ub.parse_subgroup(text)
new_toc = ub.DocField(status=ub.FieldStatusEnum.VALID, raw="", value=[ub.Link(title="A", url="https://x/a")])
new_doc = doc.model_copy(update={"prop": doc.prop.model_copy(update={"toc": new_toc})})
text = ub.emit_subgroup(new_doc)
```

### `GroupRenderData`, `SubGroupRenderData`, `BlogRenderData`

Frozen dataclasses passed to the Jinja templates as `data`. Rarely needed directly.

- `GroupRenderData(h1: str, body: str)`
- `SubGroupRenderData(frontmatter: str, toc_heading: str, h1: str, body: str, toc: list[Link] | None)`: `frontmatter` is the whole block, delimiters included.
- `BlogRenderData(frontmatter: str, h1: str, body: str)`

### `replace_subgroup_toc(text: str, toc: list[Link]) -> str`
### `replace_blog_id(text: str, kind: PageKindEnum, blog_id: str) -> str`

`m25_rewrite.py`. Text in, text out: parse, set one field (`valid_field`), emit. `replace_subgroup_toc` replaces a subgroup README's `## 文章目录` (update-subgroup and the build use it); `replace_blog_id` sets the `blog_id` of a subgroup or blog README (repair uses it). The rest of the README comes back as the emitter writes it.

```python
text = ub.replace_subgroup_toc(text, [ub.Link(title="A", url="https://x/a")])
text = ub.replace_blog_id(text, ub.PageKindEnum.blog, ub.new_blog_id())
```

---

## 5. Scan (`m31_scanner.py`)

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

The extras are `cached_property` values derived from `path`. `print()` writes one `<folder> | <H1>` line per item (the H1 value, or `None` when it is missing); `ListGroupResult.print()` used to print the field's repr and now prints the H1 value like the others.

### `iter_page_readmes(dir_blogs: Path) -> Iterator[tuple[PageKindEnum, Path]]`

Every subgroup and blog `README.md` that exists under `dir_blogs`, as `(kind, path)`: each subgroup README, then its blogs', in folder name order. Paths are built on `dir_blogs` as given (not resolved). Repair walks the tree with it.

### Validators

- `all_doc_field_valid(doc: BaseModel) -> bool` (`m11_models.py`): recursively, every `DocField` is VALID.
- `collect_doc_problems(doc: BaseModel) -> list[str]` (`m11_models.py`): the detailed version, such as `"metadata.description: INVALID — empty description"` or `"metadata.blog_id: INVALID — not a valid blog_id ..."`.
- `is_valid_group_folder_name(name: str) -> bool` (`m14_files.py`): `[A-Za-z0-9-]+`, not hidden. Also used for subgroups.
- `is_valid_group_dir(p: Path) -> bool`: a directory with a valid group name.
- `is_valid_blog_folder_name(name: str) -> bool` (`m14_files.py`): `[0-9][A-Za-z0-9-]*`.
- `is_valid_blog_dir(p: Path) -> bool`

### Checks (`m41_check.py`, `m42_git_freshness.py`)

- `collect_date_problems(metadata: BaseMetadata, today: date | None = None) -> list[str]`: cross-field problems in the style of `collect_doc_problems`: `updated_at` earlier than `created_at`, or a date after `today` (default `date.today()`). Only VALID dates are compared. `ulblog check subgroups` / `check blogs` count these as errors.
- `check_groups(result: ListGroupResult) -> list[DocCheck]`, `check_subgroups(result: ListSubGroupResult, today: date | None = None) -> list[DocCheck]`, `check_blogs(result: ListBlogResult, today: date | None = None) -> list[DocCheck]`: what `ulblog check` reports, one `DocCheck` per README that fails: groups by `collect_doc_problems`, subgroups and blogs by `collect_doc_problems` plus `collect_date_problems`. Pass a scan with `valid_only=False`.
- `DocCheck(index: int, path: str, problems: list[str])`: frozen dataclass; `index` is the 1-based position among all READMEs of its level, `path` the folder.
- `find_stale_updated_at(dir_blogs: Path) -> list[Path]` (`m42_git_freshness.py`): blog READMEs whose body (minus the local link line) differs from git `HEAD` while `updated_at` does not. Untracked files and subgroup READMEs are not reported; outside a git work tree, or without git, returns `[]`. `ulblog check blogs` prints them as warnings.

---

## 6. Config and path resolution (used by the CLI)

### `Config`

`config.py`. Frozen dataclass with eight `str` fields, default `""`: `r2_bucket_name`, `r2_domain_name`, `r2_prefix_name`, `r2_access_key`, `r2_secret_key`, `r2_endpoint`, and the optional `search_slug` (not in `repr`) and `github_repo_url`. Field names equal the `EnvVarNameEnum` member names. The three secrets and `search_slug` are excluded from `repr`.

- `Config.load(**overrides: str | None) -> Config`: read each `EnvVarNameEnum` variable from `os.environ`; a non-empty override wins, `None` or `""` falls back to the env var. An unknown field name raises `TypeError`. Missing variables become `""`.
- `config.require(*fields: str) -> None`: raise `ConfigError` listing the env var name of each empty field.
- `config.require_link() -> None`: `r2_domain_name` and `r2_prefix_name`, enough to build public links.
- `config.require_r2() -> None`: the six `r2_*` fields, needed to talk to R2.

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

`m15_cli_args.py`. Turn an absolute path, a repo-relative `blogs/...` path, or a path relative to `blogs/` into an absolute path; raise `ValueError` if it is not under the repo `blogs/`, has the wrong depth (1, 2, 3), or has an invalid folder name. Tied to the repo layout; library users rarely need them.

### `normalize_str_list(value: str | list | tuple | None) -> list[str] | None`

`m15_cli_args.py`. A multi-value argument from python-fire (`--x a` is a str, `--x a,b` a tuple, `--x '["a","b"]'` a list) as a list of stripped strings; `None`, `""` or an empty list give `None` (no filter).

---

## 7. Create READMEs

### `init_group(dir_path: Path, h1: str) -> Path`
### `init_subgroup(dir_path: Path, h1: str, description: str = "") -> Path`
### `init_blog(dir_path: Path, h1: str, author: str, description: str = "") -> Path`

`m62_init.py`. Write `dir_path/README.md` (creating parent dirs) and return its path. Subgroup and blog get a front matter with a new `blog_id`, the `description`, `author` (blog only), and today as both `created_at` and `updated_at`; a subgroup also gets an empty `## 文章目录`. An empty `description` is written as `description: ""`, which parses as INVALID until filled in. No domain or prefix is needed. Raise `FileExistsError` if the README exists.

```python
readme = ub.init_blog(tmp_path / "01-my-blog", h1="My Blog", author="UbdemoAuthor", description="What it covers.")
doc = ub.parse_blog(readme.read_text(encoding="utf-8"))
assert doc.metadata.blog_id.is_valid and doc.metadata.description.is_valid
```

---

## 8. Repair blog IDs

### `repair_blog_ids(dir_blogs: Path | None = None, real_run: bool = False, verbose: bool = False) -> RepairReport`

`m63_repair.py`. Scan every subgroup and blog README (`iter_page_readmes`):

- A VALID `blog_id` is **never changed** (it is part of a published URL). Only MISSING ones get a new unique ID (drafts included). Nothing else is repaired: links are not stored, so no domain or prefix is needed.
- An INVALID `blog_id` raises `InvalidBlogIdError` before anything is written, showing the bad value: it is almost always a typo of a published ID, so the author restores it by hand instead of getting a new URL.
- Two docs with the same VALID ID raise `DuplicateBlogIdError` before anything is written.
- A README whose front matter is not valid YAML is skipped and listed in `unreadable` (re-emitting it would drop the author's fields).
- Raises `FileNotFoundError` if `dir_blogs` does not exist.
- Writes go through `replace_blog_id` (front matter normalized, body kept), only when `real_run=True`.

```python
report = ub.repair_blog_ids(dir_blogs=blogs)
for upd in report.to_update:
    print(upd.path, upd.level.value, upd.blog_id.old, "->", upd.blog_id.new)
print(report.in_scope, report.blog_id_generated_count(), report.unreadable)
```

Report types (frozen dataclasses):

- `RepairReport(real_run: bool, in_scope: int, to_update: list[DocUpdate], unreadable: list[Path] = [])`; method `blog_id_generated_count() -> int`.
- `DocUpdate(path: Path, level: DocLevelEnum, blog_id: FieldChange)`: one per document that gets a new ID.
- `FieldChange(old: str | None, new: str)`: `old=None` means it was MISSING.
- `DocLevelEnum`: an alias of `PageKindEnum` (`subgroup`, `blog`).
- `DuplicateBlogIdError(ValueError)`: the message lists each duplicate ID with its file URIs.
- `InvalidBlogIdError(ValueError)`: the message lists each INVALID ID with its file.

---

## 9. Update subgroup tables of contents

### `update_all_subgroups(domain: str, prefix: str, dir_blogs: Path | None = None, subgroups: list[str] | None = None, real_run: bool = False, verbose: bool = False) -> SubGroupUpdateReport`

`m64_update_subgroup.py`. For each subgroup (or only the `"<group>/<subgroup>"` names in `subgroups`), rebuild `## 文章目录` from its blogs in folder order, each entry `- [h1](build_blog_url(blog_id, domain, prefix))`. Blogs are selected by `select_toc_blogs` (run `repair_blog_ids` first). Subgroups without a README are skipped; one whose front matter is not valid YAML is skipped and listed in `unreadable`. Writes only when `real_run=True` and the text changed.

```python
report = ub.update_all_subgroups(domain="example.com", prefix="blogs", dir_blogs=blogs, subgroups=["by-topic/sample-roadmap"], real_run=True)
assert report.unmatched == []          # a typo in `subgroups` shows up here, not as an error
print(report.updated_count, report.unchanged_count)
```

### `select_toc_blogs(blogs: list[Blog]) -> list[Blog]`

`m52_toc.py`, like the next two. The blogs of one subgroup (scanner `Blog` items) that get a TOC entry, in the given order: those whose `blog_id` and `h1` are both VALID and that are not drafts. The builder uses the same selection for the subgroup's AI reader prompt and its published 文章目录, so the TOC and the prompt always list the same posts.

### `build_toc_links(blog_docs: list[Blog], domain: str, prefix: str) -> list[Link]`

The 文章目录 entries of one subgroup: `Link(h1, build_blog_url(blog_id, domain, prefix))` for each post `select_toc_blogs` picks. `update_all_subgroups` writes them into the README; the builder renders the same list onto the published page (`PageSpec.toc`).

### `build_toc_articles(blogs: list[Blog], domain: str, prefix: str) -> list[Link]`

The subgroup AI reader list: the same posts as `build_toc_links`, each `Link(h1, build_blog_md_url(...))`, i.e. linking `index.md` instead of the page.

- `SubGroupUpdateReport(real_run: bool, items: list[SubGroupUpdateItem], unmatched: list[str] = [], unreadable: list[Path] = [])`; properties `updated_count`, `unchanged_count`.
- `SubGroupUpdateItem(path: Path, blog_count: int, changed: bool)`: `path` is the README.

---

## 10. Render

`strip_frontmatter` is in section 4.

### `render_markdown_to_html(content: str, title: str | None = None, header_html: str = "", head_html: str = "") -> str`

`m54_renderer.py`. Render markdown (front matter allowed, stripped) into a standalone HTML5 page: `tables` and `toc` extensions, a TOC of H2 headings only placed right after the H1, Pygments highlighting with line numbers and a Copy button for fenced code with a language, and ```` ```mermaid ```` blocks left for mermaid.js (the vendored copy at `../` + `MERMAID_VENDOR_PATH`; the script is added only when the page has a mermaid block). The `<head>` carries `ROBOTS_META_CONTENT` and `REFERRER_META_CONTENT`. `header_html` is inserted right after the first `</h1>` (at the top of the body if there is no H1); `head_html` is appended inside `<head>`. The builder passes `render_page_header_html(spec)` and `render_head_html(spec)`. `title` defaults to the first H1, then `DEFAULT_SITE_TITLE` (`"Ubdemo Blog"`).

```python
html = ub.render_markdown_to_html("# Hello\n\n## Part 1\n\ntext\n")
```

### Page header (`m53_page.py`)

What the builder adds around the author's markdown. Nothing here is ever written to the source README.

- `PageKindEnum(str, Enum)`: `blog`, `subgroup` (defined in `m11_models.py`).
- `PageSpec(kind, blog_id, page_url, md_url, ai_reader_url, title="", description="", author="", created_at="", updated_at="", toc: list[Link] | None = None)`: frozen, picklable dataclass; `title` is the H1; the text fields are empty when the field is not VALID. `toc` (subgroup only) is the 文章目录 the builder renders in place of the README's, in `index.html` and `index.md`.
- `make_page_spec(kind: PageKindEnum, blog_id: str, metadata: BaseMetadata, h1: DocField, domain: str, prefix: str, articles: list[Link] | None = None, toc: list[Link] | None = None) -> PageSpec`: fills a `PageSpec` from a parsed doc: the page and `index.md` URLs, the AI reader URL (a blog's own `index.md`, or for a subgroup the `articles` from `build_toc_articles`), the VALID text fields (others `""`), and `toc` (from `build_toc_links`). The builder calls it in the main process.
- `render_page_header_html(spec: PageSpec) -> str`: the page info widget, one `<header class="ub-page-header">` card: a list of rows (主题, 作者, 发布于, 更新于, 本文链接 or 本系列链接 on a subgroup page; empty values skipped), the AI reader as the last row (badge `📖🤖 AI 伴读`, label `用 AI 读这篇文章, 或者边读边问:` on a blog page, `让 AI 带你读完这个系列:` on a subgroup page), then a chip bar (`ID <blog_id>`, `Copy link`, `Copy raw link`, `Copy share text`, `raw ↗` to `index.md`).
- `render_share_text(spec: PageSpec) -> str`: the value of `Copy share text`: `# <title>`, a blank line, then `- 主题: ...`, `- 作者: ...`, `- 发布于: ...`, `- 更新于: ...`, `- 本文链接: <page_url>` (no AI reader link); empty rows and an empty title are left out.
- `render_head_html(spec: PageSpec) -> str`: `<link rel="alternate" type="text/markdown" href="index.md">`, `<meta name="description">` (if set) and Open Graph tags: `og:title` and `og:description` (if set), `og:type=article`, `og:url` (the page's own `page_url`).

### AI reader links (`m51_ai_reader.py`)

A deep link is `AI_READER_BASE_URL` + the prompt encoded like JavaScript `encodeURIComponent`. Prompts point at `index.md`, never at the HTML. The prompt templates live in `constants.py`.

- `build_deeplink(prompt: str) -> str`
- `build_blog_prompt(md_url: str) -> str`, `build_blog_ai_reader_url(md_url: str) -> str`: one post, its own `index.md` only.
- `build_subgroup_prompt(articles: list[Link]) -> str`, `build_subgroup_ai_reader_url(articles: list[Link]) -> str`: `articles` is one `Link(title, md_url)` per post, the same posts as the 文章目录 (`select_toc_blogs`).

```python
url = ub.build_blog_ai_reader_url(ub.build_blog_md_url(blog_id, domain, prefix))
assert url.startswith(ub.AI_READER_BASE_URL)
```

---

## 11. Build

### `is_copyable_asset(path: Path) -> bool`

Defined in `m14_files.py`. `True` for a suffix in `COPYABLE_SOURCE_EXTS` (case-insensitive), or an `.html` file whose name ends with `-viz.html`. `index.html` and other `.html` files return `False`.

### `build_one_blog(md_path: Path, spec: PageSpec, dir_built_root: Path) -> BuiltBlog`

`m66_build_worker.py` (the build's process-pool worker). Render one README to `dir_built_root/<spec.blog_id>/index.html` with the page header from `spec`, write the README minus its local link line (`strip_local_link`) as `index.md` next to it (with `## 文章目录` replaced by `spec.toc` when set, in both files), and copy its copyable sibling files, hashing each file it writes into `BuiltBlog.objects`. `_plan.md` and other `.md` files are never copied. Assumes the caller has validated `blog_id`.

### `build_all_blogs(domain: str, prefix: str, dir_blogs: Path | None = None, dir_built: Path | None = None, workers: int | None = None, skip_invalid: bool = True, real_run: bool = False, verbose: bool = False, dir_llms_txt: Path | None = None, search_slug: str = "", github_repo_url: str = "") -> BuildReport`

`m67_builder.py`. Build every blog and subgroup with a VALID `blog_id`, except drafts (listed in `BuildReport.drafts`). Other front matter fields are shown in the page header when VALID and left out otherwise. Groups are never built. `domain` and `prefix` are needed for the absolute links in the page header and the AI reader prompts.

- `real_run=True` **deletes `dir_built` first**, writes the local link line of every buildable source README (`sync_local_link`, before rendering), then renders with that line stripped (`index.md` is the source minus it); dry-run writes nothing and reports what would be built and which READMEs' local link would change.
- It also writes `llms.txt` and `llms-full.txt` with `write_llms_txt` into `dir_llms_txt` (default `default_dir_llms_txt(dir_blogs)`, the `ulblog-search` skill folder next to `blogs/`), never into `dir_built`; same dry-run rule, reported in `BuildReport.llms_txt_updated`.
- A real run also writes the build manifest with `write_build_manifest` (see below).
- With `search_slug` (validated first; `ValueError` before any write, the message never shows the slug), a real run also writes the private search page `dir_built/<search_slug>/index.html` (see "Private search page" below); `BuildReport.search_entries` counts its pages.
- No VALID `blog_id`: skipped with a reason if `skip_invalid`, else `ValueError`.
- Duplicate `blog_id`: always `ValueError`.
- `workers=None` uses `os.cpu_count()` processes; `1` is serial.

```python
report = ub.build_all_blogs(domain="example.com", prefix="blogs", dir_blogs=Path("blogs"), dir_built=tmp_path / "out", workers=1, real_run=True)
for b in report.built:
    assert (b.out_dir / ub.INDEX_HTML_FILENAME).is_file()
    assert (b.out_dir / ub.RAW_MD_FILENAME).is_file()
for s in report.skipped:
    print(s.md_path, s.reason)
```

- `BuildReport(built: list[BuiltBlog], skipped: list[SkippedBlog], link_updated: list[Path] = [], llms_txt_updated: list[Path] = [], drafts: list[Path] = [], search_entries: int = 0)`: `drafts` are the draft READMEs, not built; `search_entries` is the number of pages on the search page (0 when none was written).
- `BuiltBlog(md_path: Path, blog_id: str, out_dir: Path, objects: list[BuiltObject] = [])` (`m66_build_worker.py`): `objects` are the files the worker wrote, each hashed as it was written (empty on a dry run).
- `SkippedBlog(md_path: Path, reason: str)`

### Local search index (`m56_llms_txt.py`)

The index the `ulblog-search` skill reads. Local only: it lists every page, so it is never published.

- `write_llms_txt(domain: str, prefix: str, dir_blogs: Path, dir_out: Path | None = None, real_run: bool = True) -> list[Path]`: scan `dir_blogs` and write `LLMS_TXT_FILENAME` (`llms.txt`, one line per subgroup) and `LLMS_FULL_TXT_FILENAME` (`llms-full.txt`, each subgroup followed by its posts, indented 4 spaces) into `dir_out`. Returns the files that changed (or would, on a dry run); unchanged files are not rewritten.
- `default_dir_llms_txt(dir_blogs: Path) -> Path`: `dir_blogs.parent / ".claude/skills" / LLMS_TXT_SKILL_NAME` (`ulblog-search`).
- `render_llms_txt(subgroups: list[tuple[SubGroup, list[Blog]]], domain: str, prefix: str, full: bool) -> str`: the header holds the URL templates `https://<domain>/<prefix>/<blog_id>/index.md` and `.../index.html` once; each entry is `- <blog_id> <H1> | <description>` (` | <description>` left out when it is not VALID). Groups get no line; pages without a VALID `blog_id` and H1, and drafts, are left out.

### Private search page (`m55_search_page.py`)

The one page that lists every published page, for the owner only, protected by its unguessable path `<prefix>/<slug>/`.

- `SEARCH_SLUG_LENGTH = 20`; `is_valid_search_slug(slug: str) -> bool` (`m12_ids.py`): exactly 20 characters of `BLOG_ID_CHARSET` (so never a valid `blog_id`). Generate one with `new_blog_id(length=SEARCH_SLUG_LENGTH)`.
- `SearchEntry(kind, blog_id, title, url, source_path, github_url, folders, description)`: frozen dataclass; `kind` is `SEARCH_KIND_BLOG` (`"blog"`) or `SEARCH_KIND_SUBGROUP` (`"subgroup"`); `source_path` is relative to the repo root (`blogs/...README.md`); `github_url` is `<repo url>/blob/HEAD/<source_path>` or `""`; `folders` is `group / subgroup[ / post]`.
- `collect_search_entries(dir_blogs: Path, domain: str, prefix: str, github_repo_url: str = "") -> list[SearchEntry]`: subgroups and non-draft posts with a VALID `blog_id` and H1, in scan order. Bodies are not indexed (about 0.6 KB per post).
- `render_search_page(entries: list[SearchEntry], title: str = "博客搜索") -> str`: one self-contained page (noindex, no-referrer, nothing external); the index is embedded as JSON with every `<` escaped.
- `write_search_page(dir_built: Path, search_slug: str, entries: list[SearchEntry]) -> Path`: writes `dir_built/<slug>/index.html`; `ValueError(INVALID_SEARCH_SLUG_MESSAGE)` for an invalid slug.

### Build manifest (`m61_build_manifest.py`)

What the last real build was made from, so publish and delete-orphans can refuse a stale build.

- `MANIFEST_SUFFIX = "-manifest.json"`; `manifest_path(dir_built: Path) -> Path`: `<dir_built>-manifest.json`, next to the output folder (`tmp/build/blogs-manifest.json`), never inside it.
- `BuildManifest(domain: str, prefix: str, fingerprint: str, skipped: list[str] = [], drafts: list[str] = [], search_slug_sha256: str = "", objects: list[BuiltObject] = [])`: frozen dataclass; `skipped` and `drafts` are source paths; `search_slug_sha256` is `hash_search_slug(slug)` (SHA-256 hex, `""` for no search page), so the slug itself is never stored.
- `fingerprint_sources(dir_blogs: Path) -> str`: SHA-256 over relative path, size and `mtime_ns` of every `README.md` and copyable asset (`stat` only). `_plan.md` and other local-only files do not count.
- `BuiltObject(key: str, source: str, blog_id: str, md5: str, size: int)`: one file the build wrote; `key` is relative to the output folder, `source` is the README relative to the repo root (`""` for the vendor file and the search page). `BuildManifest.objects: list[BuiltObject]` lists them all, sorted by source then key; the main process hashes its own files with `hash_file(path) -> (md5 hex, size)` (`m14_files.py`).
- `write_build_manifest(dir_built, dir_blogs, domain, prefix, skipped=None, drafts=None, search_slug="", objects=None) -> Path`, `read_build_manifest(dir_built) -> BuildManifest | None`.
- `check_build_is_fresh(dir_built, dir_blogs, domain, prefix, search_slug="") -> BuildManifest`: raises `StaleBuildError(RuntimeError)` when there is no manifest, it records another domain or prefix or another search slug, or the fingerprint changed.

---

## 12. Publish to R2 (`m72_publisher.py`)

Both functions take an authenticated boto3 S3 client for R2:

```python
import boto3
s3_client = boto3.client("s3", aws_access_key_id=..., aws_secret_access_key=..., endpoint_url="https://<account_id>.r2.cloudflarestorage.com", region_name="auto")
```

Only files at exactly `dir_built/<blog_id>/<file>` with a suffix in `ALLOWED_PUBLIC_FILE_EXTS`, or named exactly `RAW_MD_FILENAME` (`index.md`, served as `text/markdown; charset=utf-8`), count; any other `.md` such as `_plan.md` is never uploaded; root-level files, nested dirs, and dotfiles are ignored; the one exception is the file at `dir_built/` + `MERMAID_VENDOR_PATH`, uploaded with `Cache-Control: public, max-age=31536000, immutable` (the build writes it when a page has a diagram). `delete_r2_orphans` never counts anything under `<prefix>/_vendor/` as an orphan. The key is `<prefix>/<blog_id>/<file>` (`prefix` stripped of `/`). Both raise `FileNotFoundError` / `NotADirectoryError` for a bad `dir_built`. `domain` only affects the URLs in logs and reports.

### `publish_all_blogs(s3_client, bucket: str, prefix: str, domain: str, dir_built: Path | None = None, real_run: bool = False, verbose: bool = False, dir_blogs: Path | None = None, workers: int = DEFAULT_PUBLISH_WORKERS, search_slug: str = "") -> PublishReport`

Three stages. One `ListObjectsV2` pass collects remote ETags; the local MD5s come from the build manifest (`BuildManifest.objects`, hashed by the build workers), so no local file is read, and the output must hold exactly the listed files or `StaleBuildError` is raised; without `dir_blogs` (no manifest), `workers` threads hash the files instead. The main thread then compares, in sorted key order: an object whose ETag equals the local MD5 is skipped, otherwise it is `create` (absent) or `update` (different). With `real_run=True`, `workers` threads upload with `PutObject` plus `ContentType` and `ContentMD5` (the digest from the hashing stage). Reports and log lines keep the sorted order whatever `workers` is. `DEFAULT_PUBLISH_WORKERS` is `16`. **Never deletes.** Raises `ValueError` for a file over 5 MB (single-part upload keeps ETag equal to MD5). Given `dir_blogs`, first runs `check_build_is_fresh` and raises `StaleBuildError` on a stale build, or when the output holds a file the manifest does not list or lacks one it lists; `None` skips the check (the CLI always passes it).

```python
report = ub.publish_all_blogs(s3_client=s3_client, bucket="my-bucket", prefix="public-blogs", domain="blogs.example.com", dir_built=dir_built, real_run=True)
for u in report.uploaded:
    print(u.action, u.s3_url, u.content_type)
```

`mask_search_slug(text: str, search_slug: str) -> str` (`m12_ids.py`) replaces the slug with `<search-page>`; publish uses it on every log line, the CLI on its JSON; the one exception is the last line of a real run, `🔎 search page: <full URL>`.

### `delete_r2_orphans(s3_client, bucket: str, prefix: str, domain: str, dir_built: Path | None = None, real_run: bool = False, verbose: bool = False, dir_blogs: Path | None = None, search_slug: str = "") -> DeleteReport`

Orphans are keys under `<prefix>/` on R2 with no local counterpart; `real_run=True` deletes them in batches of 1000. If `dir_built` has no `index.html` at all, raises `BuildArtifactsMissingError` instead of treating the whole bucket as orphans. Given `dir_blogs` it also raises `StaleBuildError` on a stale build or, the same check as publish (new with the module split), when files were added to or removed from `dir_built` after the build (a removed file would make its live object look like an orphan); and `UnsafeDeleteError` when the manifest lists skipped pages or when an orphan's `blog_id` still appears in the raw text of a README that is not a draft. To take a post down, set `draft: true`, rebuild, then delete.

Report types (frozen dataclasses):

- `PublishReport(bucket: str, prefix: str, real_run: bool, uploaded: list[PublishedObject], skipped: list[SkippedObject])`
- `PublishedObject(local_path: Path, s3_key: str, s3_url: str, size: int, content_type: str, action: str)`: `action` is `"create"` or `"update"`.
- `SkippedObject(local_path: Path, s3_key: str, s3_url: str, etag: str)`
- `DeleteReport(bucket: str, prefix: str, real_run: bool, orphans: list[str], deleted: list[str])`
- `BuildArtifactsMissingError(RuntimeError)`
- `UnsafeDeleteError(RuntimeError)`
- `DEFAULT_PUBLISH_WORKERS = 16`

### R2 helpers (`m71_r2.py`)

The thin boto3 layer under publish and delete-orphans; each takes the same S3 client.

- `list_remote_etags(s3_client, bucket: str, prefix: str) -> dict[str, str]`: the key and ETag (quotes stripped) of every object under `<bucket>/<prefix>/`, in one paginated ListObjectsV2 pass; the trailing `/` keeps sibling prefixes such as `<prefix>-backup/` out. The keys alone are `list(result)`.
- `put_object_with_md5(s3_client, bucket: str, key: str, body: bytes, md5_hex: str, content_type: str, cache_control: str | None = None) -> None`: one single-part PutObject with `ContentType` and `ContentMD5` (R2 rejects a body that does not match `md5_hex`).
- `delete_keys(s3_client, bucket: str, keys: list[str]) -> list[str]`: DeleteObjects in batches of 1000; returns the keys sent.
- `guess_content_type(path: Path) -> str`: an explicit map (`.html` and `.htm` `text/html; charset=utf-8`, `.md` `text/markdown; charset=utf-8`, images, `.css`, `.js`), then `mimetypes`, then `application/octet-stream`.
- `IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"`: sent with the versioned vendor file only.

---

## 13. Full pipeline

```python
from pathlib import Path
import cookiecutter_pywf_unlisted_blog_demo.api as ub

blogs, out = Path("blogs"), Path("tmp/build/blogs")
ub.repair_blog_ids(dir_blogs=blogs, real_run=True)          # InvalidBlogIdError / DuplicateBlogIdError: fix by hand
ub.update_all_subgroups(domain=domain, prefix=prefix, dir_blogs=blogs, real_run=True)
# check: collect_doc_problems + collect_date_problems on every doc (what `ulblog check` does)
ub.build_all_blogs(domain=domain, prefix=prefix, dir_blogs=blogs, dir_built=out, real_run=True)  # also writes tmp/build/blogs-manifest.json
ub.publish_all_blogs(s3_client=s3_client, bucket=bucket, prefix=prefix, domain=domain, dir_built=out, dir_blogs=blogs, real_run=True)
ub.delete_r2_orphans(s3_client=s3_client, bucket=bucket, prefix=prefix, domain=domain, dir_built=out, dir_blogs=blogs)  # dry-run: review report.orphans first
```

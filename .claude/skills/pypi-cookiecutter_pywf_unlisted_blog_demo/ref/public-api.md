# cookiecutter_pywf_unlisted_blog_demo public API reference (v0.1.1)

Every name below is importable from `cookiecutter_pywf_unlisted_blog_demo.api`. Examples use:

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
- `local_link`: `format_local_link_line(url) -> str`; `read_blog_id(text) -> str | None` (the VALID `blog_id` of a README, else `None`); `set_local_link(text, url) -> str` (exactly one local link line right below the H1, one blank line on each side, other local link lines dropped; text returned as is without an H1); `strip_local_link(text) -> str` (removes every local link line and one neighbouring blank line, undoing `set_local_link`); `sync_local_link(md_path, domain, prefix, real_run=True) -> bool` (apply it to one file from its own `blog_id`; `True` when it changed or would change; a file without a VALID `blog_id` is left alone).
- `BuildReport.link_updated: list[Path]`: READMEs whose local link line the build changed (or would, on a dry run).
- Both subgroups and blogs are built into `<dir_built>/<blog_id>/index.html` plus `index.md` (the README minus its local link line) plus assets; the build output maps 1:1 to `s3://<bucket>/<prefix>/`.
- A body containing a hand-written AI reader link (`AI_READER_BASE_URL`) parses as INVALID: the build adds that link.
- **Default paths:** `dir_blogs=None` means `<package parent>/blogs`, `dir_built=None` means `<package parent>/tmp/blogs`. These are right only in a source checkout of this repo; from any other project, pass both explicitly.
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
| `LINK_FORMAT` | `"[{title}]({url})"` | |
| `TOC_ENTRY_FORMAT` | `"- [{title}]({url})"` | |
| `INDEX_HTML_FILENAME` | `"index.html"` | The rendered page in each `<blog_id>/` |
| `RAW_MD_FILENAME` | `"index.md"` | Verbatim copy of the source README, published next to `index.html`; the only `.md` ever published |
| `AI_READER_BASE_URL` | `"https://mini-tools.easyscalecloud.com/tools/chatbot-deeplink-fallback#q="` | Prefix of every AI reader deep link; the prompt follows, URL-encoded |
| `ROBOTS_META_CONTENT` | `"noindex,nofollow"` | `<meta name="robots">` on every rendered page |
| `REFERRER_META_CONTENT` | `"no-referrer"` | `<meta name="referrer">`, so the page URL never leaks through `Referer` |

Enums:

- `MetadataKeyEnum(str, Enum)`: the front matter keys in the order the emitter writes them: `blog_id`, `description`, `author` (blog only), `created_at`, `updated_at`.
- `EnvVarNameEnum(str, Enum)`: `r2_bucket_name = "ULBLOG_R2_BUCKET_NAME"`, `r2_domain_name = "ULBLOG_R2_DOMAIN_NAME"`, `r2_prefix_name = "ULBLOG_R2_PREFIX_NAME"`, `r2_access_key = "ULBLOG_R2_ACCESS_KEY"`, `r2_secret_key = "ULBLOG_R2_SECRET_KEY"`, `r2_endpoint = "ULBLOG_R2_ENDPOINT"`.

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
| `BaseMetadata` | `blog_id: DocField[str]`, `description: DocField[str]`, `created_at: DocField[date]`, `updated_at: DocField[date]` |
| `SubGroupMetadata(BaseMetadata)` | same |
| `BlogMetadata(BaseMetadata)` | `+ author: DocField[str]` |
| `BaseProperty` | `h1: DocField[str]`, `body: DocField[str]` |
| `GroupProperty(BaseProperty)`, `BlogProperty(BaseProperty)` | same |
| `SubGroupProperty(BaseProperty)` | `+ toc: DocField[list[Link]]` |
| `GroupDoc` | `prop: GroupProperty` |
| `SubGroupDoc` | `metadata: SubGroupMetadata`, `prop: SubGroupProperty` |
| `BlogDoc` | `metadata: BlogMetadata`, `prop: BlogProperty` |

All fields default to an empty (MISSING) value, so `BlogDoc()` is a valid "nothing found" document.

Validity rules applied by the parser: `blog_id` must pass `is_valid_blog_id` (an all-digit ID that YAML loads as an int is compared as text); `h1`, `description`, `author` must be non-empty strings (`description: ""` is INVALID); `created_at` / `updated_at` must be `YYYY-MM-DD`, quoted or not, with no time part; `body` is MISSING when empty and INVALID when it contains `AI_READER_BASE_URL` (the value is kept, so a write-back does not lose it); `toc` is MISSING without a `## 文章目录` heading, VALID (possibly `[]`) with one. A front matter block that is not a YAML mapping makes every metadata field INVALID with the YAML error.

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

### `build_blog_md_url(blog_id: str, domain: str, prefix: str) -> str`

The public URL of a page's raw markdown, `https://<domain>/<prefix>/<blog_id>/index.md`.

```python
ub.build_blog_md_url("xY8kP2mNqR4tWvZ7", "ubdemo-blogs.example.com", "blogs")
# 'https://ubdemo-blogs.example.com/blogs/xY8kP2mNqR4tWvZ7/index.md'
```

---

## 4. Parse and emit

### `parse_group(content: str) -> GroupDoc`
### `parse_subgroup(content: str) -> SubGroupDoc`
### `parse_blog(content: str) -> BlogDoc`

Parse a README's markdown text. Order: YAML front matter (`yaml.safe_load`; closing `---` searched in the first 30 lines; unclosed means no front matter), H1, then the body byte for byte. Unknown front matter keys are ignored. `parse_group` skips any front matter. `parse_subgroup` splits the `## 文章目录` section out of the body into `toc`. They never raise.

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

The inverse of parse: render a Doc back to markdown, always ending with a newline. The front matter is normalized: keys in `MetadataKeyEnum` order, `blog_id` bare, text and dates double-quoted (JSON string syntax). A VALID field is written canonically; an INVALID one is written back as its quoted `raw` text, so nothing the author typed is lost; a MISSING one is left out, except `blog_id`, which is always written (`blog_id:` when empty). The body is kept byte for byte. For a subgroup, `toc` VALID writes the `## 文章目录` section (heading only when `[]`), `toc` not VALID omits it.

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
- `SubGroupRenderData(frontmatter: str, toc_heading: str, h1: str, body: str, toc: list[Link] | None)`: `frontmatter` is the whole block, delimiters included.
- `BlogRenderData(frontmatter: str, h1: str, body: str)`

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
- `collect_doc_problems(doc: BaseModel) -> list[str]`: the detailed version, such as `"metadata.description: INVALID — empty description"` or `"metadata.blog_id: INVALID — not a valid blog_id ..."`.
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
### `init_subgroup(dir_path: Path, h1: str, description: str = "") -> Path`
### `init_blog(dir_path: Path, h1: str, author: str, description: str = "") -> Path`

Write `dir_path/README.md` (creating parent dirs) and return its path. Subgroup and blog get a front matter with a new `blog_id`, the `description`, `author` (blog only), and today as both `created_at` and `updated_at`; a subgroup also gets an empty `## 文章目录`. An empty `description` is written as `description: ""`, which parses as INVALID until filled in. No domain or prefix is needed. Raise `FileExistsError` if the README exists.

```python
readme = ub.init_blog(tmp_path / "01-my-blog", h1="My Blog", author="UbdemoAuthor", description="What it covers.")
doc = ub.parse_blog(readme.read_text(encoding="utf-8"))
assert doc.metadata.blog_id.is_valid and doc.metadata.description.is_valid
```

---

## 8. Repair blog IDs

### `repair_blog_ids(dir_blogs: Path | None = None, real_run: bool = False, verbose: bool = False) -> RepairReport`

Scan every subgroup and blog README:

- A VALID `blog_id` is **never changed** (it is part of a published URL). MISSING or INVALID ones get a new unique ID. Nothing else is repaired: links are not stored, so no domain or prefix is needed.
- Two docs with the same VALID ID raise `DuplicateBlogIdError` before anything is written.
- A README whose front matter is not valid YAML is skipped and listed in `unreadable` (re-emitting it would drop the author's fields).
- Raises `FileNotFoundError` if `dir_blogs` does not exist.
- Writes go through `emit_*` (front matter normalized, body kept), only when `real_run=True`.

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
- `DocLevelEnum(str, Enum)`: `subgroup`, `blog`.
- `DuplicateBlogIdError(ValueError)`: the message lists each duplicate ID with its file URIs.

---

## 9. Update subgroup tables of contents

### `update_all_subgroups(domain: str, prefix: str, dir_blogs: Path | None = None, subgroups: list[str] | None = None, real_run: bool = False, verbose: bool = False) -> SubGroupUpdateReport`

For each subgroup (or only the `"<group>/<subgroup>"` names in `subgroups`), rebuild `## 文章目录` from its blogs in folder order, each entry `- [h1](build_blog_url(blog_id, domain, prefix))`. Blogs are selected by `select_toc_blogs` (run `repair_blog_ids` first). Subgroups without a README are skipped; one whose front matter is not valid YAML is skipped and listed in `unreadable`. Writes only when `real_run=True` and the text changed.

```python
report = ub.update_all_subgroups(domain="example.com", prefix="blogs", dir_blogs=blogs, subgroups=["by-topic/sample-roadmap"], real_run=True)
assert report.unmatched == []          # a typo in `subgroups` shows up here, not as an error
print(report.updated_count, report.unchanged_count)
```

### `select_toc_blogs(blogs: list[Blog]) -> list[Blog]`

The blogs of one subgroup (scanner `Blog` items) that get a TOC entry, in the given order: those whose `blog_id` and `h1` are both VALID. The builder uses the same selection for the subgroup's AI reader prompt, so the TOC and the prompt always list the same posts.

- `SubGroupUpdateReport(real_run: bool, items: list[SubGroupUpdateItem], unmatched: list[str] = [], unreadable: list[Path] = [])`; properties `updated_count`, `unchanged_count`.
- `SubGroupUpdateItem(path: Path, blog_count: int, changed: bool)`: `path` is the README.

---

## 10. Migrate from the old format

The old format kept `blog_id` alone in the front matter and the other fields in a blockquote under the H1 (`> - **主题**: ...`, `> - **作者**: ...`, `> - **更新时间**: ...`, `> - **本文链接**: [...](...)`). Migration moves them into the front matter: 主题 -> `description`, 作者 -> `author` (blogs only), 更新时间 -> both `created_at` and `updated_at`, 本文链接 dropped. On a subgroup, the old hand-written AI reading line (link text `让 AI 带你读完这个系列`, or any link starting with `AI_READER_BASE_URL`) right above `## 文章目录` is dropped too. A value already in the front matter wins. Idempotent.

### `migrate_text(text: str, level: MigrateLevelEnum) -> str | None`

The migrated text, or `None` if `text` has no old blockquote (or its front matter is not valid YAML).

### `migrate_metadata(dir_blogs: Path | None = None, real_run: bool = False, verbose: bool = False) -> MigrateReport`

Run `migrate_text` on every subgroup and blog README in folder order; write only when `real_run=True`.

```python
report = ub.migrate_metadata(dir_blogs=blogs)       # dry-run
print(report.scanned, [str(i.path) for i in report.migrated])
```

- `MigrateReport(real_run: bool, scanned: int, migrated: list[MigrateItem])`
- `MigrateItem(path: Path, level: MigrateLevelEnum)`
- `MigrateLevelEnum(str, Enum)`: `subgroup`, `blog`.
- `LegacyQuoteKeyEnum(str, Enum)`: the old blockquote keys, `topic = "主题"`, `author = "作者"`, `update_at = "更新时间"`, `link = "本文链接"`.

---

## 11. Render

### `strip_frontmatter(content: str) -> str`

Remove a leading `---` ... `---` block.

### `render_markdown_to_html(content: str, title: str | None = None, header_html: str = "", head_html: str = "") -> str`

Render markdown (front matter allowed, stripped) into a standalone HTML5 page: `tables` and `toc` extensions, a TOC of H2 headings only placed right after the H1, Pygments highlighting with line numbers and a Copy button for fenced code with a language, and ```` ```mermaid ```` blocks left for mermaid.js (v11 from jsDelivr). The `<head>` carries `ROBOTS_META_CONTENT` and `REFERRER_META_CONTENT`. `header_html` is inserted right after the first `</h1>` (at the top of the body if there is no H1); `head_html` is appended inside `<head>`. The builder passes `render_page_header_html(spec)` and `render_head_html(spec)`. `title` defaults to the first H1, then `"Ubdemo Blog"`.

```python
html = ub.render_markdown_to_html("# Hello\n\n## Part 1\n\ntext\n")
```

### Page header (`page.py`)

What the builder adds around the author's markdown. Nothing here is ever written to the source README.

- `PageKindEnum(str, Enum)`: `blog`, `subgroup`.
- `PageSpec(kind, blog_id, page_url, md_url, ai_reader_url, title="", description="", author="", created_at="", updated_at="")`: frozen, picklable dataclass; `title` is the H1; the text fields are empty when the field is not VALID.
- `render_page_header_html(spec: PageSpec) -> str`: the page info widget, one `<header class="ub-page-header">` card: a list of rows (主题, 作者, 发布于, 更新于, 本文链接 or 本系列链接 on a subgroup page; empty values skipped), the AI reader as the last row (badge `📖🤖 AI 伴读`, label `用 AI 读这篇文章, 或者边读边问:` on a blog page, `让 AI 带你读完这个系列:` on a subgroup page), then a chip bar (`ID <blog_id>`, `Copy link`, `Copy raw link`, `Copy share text`, `raw ↗` to `index.md`).
- `render_share_text(spec: PageSpec) -> str`: the value of `Copy share text`: `# <title>`, a blank line, then `- 主题: ...`, `- 作者: ...`, `- 发布于: ...`, `- 更新于: ...`, `- 本文链接: <page_url>` (no AI reader link); empty rows and an empty title are left out.
- `render_head_html(spec: PageSpec) -> str`: `<link rel="alternate" type="text/markdown" href="index.md">` and, if set, `<meta name="description">`.

### AI reader links (`ai_reader.py`)

A deep link is `AI_READER_BASE_URL` + the prompt encoded like JavaScript `encodeURIComponent`. Prompts point at `index.md`, never at the HTML. The prompt templates live in `constants.py`.

- `build_deeplink(prompt: str) -> str`
- `build_blog_prompt(md_url: str) -> str`, `build_blog_ai_reader_url(md_url: str) -> str`: one post, its own `index.md` only.
- `build_subgroup_prompt(articles: list[Link]) -> str`, `build_subgroup_ai_reader_url(articles: list[Link]) -> str`: `articles` is one `Link(title, md_url)` per post, the same posts as the 文章目录 (`select_toc_blogs`).

```python
url = ub.build_blog_ai_reader_url(ub.build_blog_md_url(blog_id, domain, prefix))
assert url.startswith(ub.AI_READER_BASE_URL)
```

---

## 12. Build

### `is_copyable_asset(path: Path) -> bool`

`True` for a suffix in `COPYABLE_SOURCE_EXTS` (case-insensitive), or an `.html` file whose name ends with `-viz.html`. `index.html` and other `.html` files return `False`.

### `build_one_blog(md_path: Path, spec: PageSpec, dir_built_root: Path) -> BuiltBlog`

Render one README to `dir_built_root/<spec.blog_id>/index.html` with the page header from `spec`, write the README minus its local link line (`strip_local_link`) as `index.md` next to it, and copy its copyable sibling files. `_plan.md` and other `.md` files are never copied. Assumes the caller has validated `blog_id`.

### `build_all_blogs(domain: str, prefix: str, dir_blogs: Path | None = None, dir_built: Path | None = None, workers: int | None = None, skip_invalid: bool = True, real_run: bool = False, verbose: bool = False) -> BuildReport`

Build every blog and subgroup with a VALID `blog_id`. Other front matter fields are shown in the page header when VALID and left out otherwise. Groups are never built. `domain` and `prefix` are needed for the absolute links in the page header and the AI reader prompts.

- `real_run=True` **deletes `dir_built` first**, writes the local link line of every buildable source README (`sync_local_link`, before rendering), then renders with that line stripped (`index.md` is the source minus it); dry-run writes nothing and reports what would be built and which READMEs' local link would change.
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

- `BuildReport(built: list[BuiltBlog], skipped: list[SkippedBlog], link_updated: list[Path] = [])`
- `BuiltBlog(md_path: Path, blog_id: str, out_dir: Path)`
- `SkippedBlog(md_path: Path, reason: str)`

---

## 13. Publish to R2

Both functions take an authenticated boto3 S3 client for R2:

```python
import boto3
s3_client = boto3.client("s3", aws_access_key_id=..., aws_secret_access_key=..., endpoint_url="https://<account_id>.r2.cloudflarestorage.com", region_name="auto")
```

Only files at exactly `dir_built/<blog_id>/<file>` with a suffix in `ALLOWED_PUBLIC_FILE_EXTS`, or named exactly `RAW_MD_FILENAME` (`index.md`, served as `text/markdown; charset=utf-8`), count; any other `.md` such as `_plan.md` is never uploaded; root-level files, nested dirs, and dotfiles are ignored. The key is `<prefix>/<blog_id>/<file>` (`prefix` stripped of `/`). Both raise `FileNotFoundError` / `NotADirectoryError` for a bad `dir_built`. `domain` only affects the URLs in logs and reports.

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

## 14. Full pipeline

```python
from pathlib import Path
import cookiecutter_pywf_unlisted_blog_demo.api as ub

blogs, out = Path("blogs"), Path("tmp/blogs")
ub.migrate_metadata(dir_blogs=blogs, real_run=True)  # once, only for READMEs still in the old format
ub.repair_blog_ids(dir_blogs=blogs, real_run=True)
ub.update_all_subgroups(domain=domain, prefix=prefix, dir_blogs=blogs, real_run=True)
ub.build_all_blogs(domain=domain, prefix=prefix, dir_blogs=blogs, dir_built=out, real_run=True)
ub.publish_all_blogs(s3_client=s3_client, bucket=bucket, prefix=prefix, domain=domain, dir_built=out, real_run=True)
ub.delete_r2_orphans(s3_client=s3_client, bucket=bucket, prefix=prefix, domain=domain, dir_built=out)  # dry-run: review report.orphans first
```

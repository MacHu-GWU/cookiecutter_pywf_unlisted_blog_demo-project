# ulblog CLI reference (v0.1.1)

Entry point: `ulblog = "cookiecutter_pywf_unlisted_blog_demo.cli:main"`, a python-fire class `Cli`. In a project venv run it as `.venv/bin/ulblog`.

## Conventions

- **Help:** `ulblog` with no arguments lists all groups and commands. `ulblog -h` / `ulblog --help` at the top level shows almost nothing (a python-fire quirk); `ulblog <group> --help` and `ulblog <cmd> --help` work.
- **Names:** fire accepts `repair-blog-ids` or `repair_blog_ids`, and `--real-run` or `--real_run`. Boolean flags: `--real-run` sets `True`, `--noverbose` or `--verbose=False` sets `False`.
- **Dry-run by default:** every command that changes files or R2 does nothing unless given `--real-run`.
- **Output:** single values print one line. Batch commands print a JSON report on stdout (`--print-json`, default `True`) and progress logs on stderr (`--verbose`, default `False`), so `ulblog build 2>/dev/null | jq` works.
- **Config:** `--domain`, `--prefix`, `--bucket` override `Config.load()`, which reads `ULBLOG_R2_DOMAIN_NAME`, `ULBLOG_R2_PREFIX_NAME`, `ULBLOG_R2_BUCKET_NAME`. The R2 credentials come only from `ULBLOG_R2_ACCESS_KEY`, `ULBLOG_R2_SECRET_KEY`, `ULBLOG_R2_ENDPOINT`; there are no credential flags. In this repo the variables are set by `mise.toml`, so run through `mise run` or `mise exec --`. A missing value exits `1` and names the variable. The `--dir-blogs` and `--dir-built` defaults are `<repo>/blogs` and `<repo>/tmp/blogs`.
- **Links are computed:** `update-subgroup`, `generate-index`, `build`, and `build-blog-url` need domain and prefix (flag or env); `init`, `repair-blog-ids`, `migrate-metadata`, `check`, `list`, `log` do not.
- **Exit codes:** `0` success; `1` an error (printed as `{"error": ..., "message": ...}` JSON) or a failed `check`; `2` a duplicate `blog_id` (`repair-blog-ids`) or missing build artifacts (`delete-orphans`).

## Command tree

```text
ulblog
├── list      groups | subgroups | blogs
├── check     groups | subgroups | blogs
├── init      group | subgroup | blog
├── new-blog-id        is-valid-blog-id     build-blog-url      log
├── repair-blog-ids    update-subgroup      generate-index      migrate-metadata
├── build
└── publish            delete-orphans       (contact Cloudflare R2)
```

---

## `list groups | subgroups | blogs`

Print the tree under `blogs/` as `<folder> | <H1>` lines (invalid READMEs included).

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--dir-blogs` | str | `None` (repo `blogs/`) |

```console
$ ulblog list blogs
sample-group | 示例分组
  sample-group/sample-subgroup | 示例主题一
    sample-group/sample-subgroup/01-markdown-rendering-showcase | 示例文章一: Markdown 渲染特性一览
```

## `check groups | subgroups | blogs`

Validate every README at that level. Prints each failing path with its problems (such as `metadata.description: INVALID — empty description`, or `prop.body: INVALID — hand-written AI reader link in the body; the build adds it, remove it`), then a summary; exits `1` if any fail.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--dir-blogs` | str | `None` |

```console
$ ulblog check blogs
All 1 blog(s) passed.
```

## `init group | subgroup | blog PATH`

Create `PATH/README.md`, with the folder name as H1. `PATH` is absolute, repo-relative (`blogs/...`), or relative to `blogs/`, and must be at depth 1 (group), 2 (subgroup), or 3 (blog) under the repo `blogs/` with valid folder names (blog folders start with a digit). Subgroup and blog get a YAML front matter: a new `blog_id`, `description`, `author` (blog only), and today as `created_at` and `updated_at`. Without `--description` it is written as `description: ""`, which `check` reports until filled in. No domain or prefix needed. Exits `1` if the README exists.

| Arg / flag | Applies to | Type | Default |
| :--- | :--- | :--- | :--- |
| `PATH` | all | str, positional | required |
| `--description` | subgroup, blog | str | `""` |
| `--author` | blog | str | `UbdemoAuthor` |

```console
$ ulblog init blog sample-group/sample-subgroup/02-next-post --author=Alice --description="What this post covers."
Created: /path/to/repo/blogs/sample-group/sample-subgroup/02-next-post/README.md
```

## `new-blog-id`

Print a random `blog_id`.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--length` | int | `16` |

```console
$ ulblog new-blog-id
CCDthTNVfJGbwMFi
```

## `is-valid-blog-id BLOG_ID`

Print `True` or `False` (length plus charset check).

| Arg / flag | Type | Default |
| :--- | :--- | :--- |
| `BLOG_ID` | str, positional | required |
| `--length` | int | `16` |

```console
$ ulblog is-valid-blog-id abc
False
```

## `build-blog-url BLOG_ID`

Print the public URL of a page. Once the page has been built, the local link line under the README's H1 holds the same value; before that, this is how to get it.

| Arg / flag | Type | Default |
| :--- | :--- | :--- |
| `BLOG_ID` | str, positional | required |
| `--domain` | str | `$ULBLOG_R2_DOMAIN_NAME` |
| `--prefix` | str | `$ULBLOG_R2_PREFIX_NAME` |
| `--with-index-html` | bool | `True` (`False` ends the URL with `/`) |

```console
$ ulblog build-blog-url xY8kP2mNqR4tWvZ7
https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/xY8kP2mNqR4tWvZ7/index.html
```

## `log PATH`

Parse one blog `.md` and print a JSON object with `status`, `raw`, `value`, `error` for `blog_id`, `description`, `author`, `created_at`, `updated_at`, `h1`, plus `body` (`status`, `error` only). Exits `1` if the file cannot be read.

| Arg | Type | Default |
| :--- | :--- | :--- |
| `PATH` | str, positional | required |

```console
$ ulblog log blogs/sample-group/sample-subgroup/01-markdown-rendering-showcase/README.md
```

## `repair-blog-ids`

Give every subgroup and blog without a VALID `blog_id` a new one. VALID IDs are never changed; nothing else is touched (no links to fix). A README whose front matter is not valid YAML is skipped and listed in `unreadable`. A duplicate VALID ID aborts with exit `2` before any write.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--dir-blogs` | str | `None` |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

JSON: `{"real_run", "to_update": [{"path", "level", "blog_id": {"old","new"}}], "summary": {"in_scope", "blog_id_generated", "unreadable", "unchanged"}}`.

```console
$ ulblog repair-blog-ids                 # dry-run, shows what would change
$ ulblog repair-blog-ids --real-run
```

## `update-subgroup`

Regenerate the `## 文章目录` section of subgroup READMEs from their blogs, each link built from the blog's `blog_id` plus domain and prefix. Blogs missing a VALID `blog_id` or H1 are left out. A subgroup whose front matter is not valid YAML is skipped and listed in `unreadable`.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--domain` | str | `$ULBLOG_R2_DOMAIN_NAME` |
| `--prefix` | str | `$ULBLOG_R2_PREFIX_NAME` |
| `--dir-blogs` | str | `None` |
| `--subgroups` | str (comma-separated `<group>/<subgroup>`) or list | `None` (all) |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

Names that match nothing are printed to stderr and listed in `unmatched`. JSON: `{"real_run", "updated", "unchanged", "unmatched", "unreadable", "items": [{"path", "blog_count", "changed"}]}`.

```console
$ ulblog update-subgroup --subgroups=sample-group/sample-subgroup --real-run
```

## `generate-index`

Write a local markdown index, one line per blog with a VALID H1 and `blog_id`: `- [title](url) | description: ...` (`N/A` when not VALID). Never published.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--domain` | str | `$ULBLOG_R2_DOMAIN_NAME` |
| `--prefix` | str | `$ULBLOG_R2_PREFIX_NAME` |
| `--dir-blogs` | str | `None` |
| `--out` | str | `""` (writes `<repo>/tmp/blog-index.md`); `-` prints to stdout |

```console
$ ulblog generate-index --out=-
```

## `migrate-metadata`

One-time conversion of old-format READMEs: the blockquote under the H1 (`> - **主题**`, `> - **作者**`, `> - **更新时间**`, `> - **本文链接**`) moves into the front matter as `description`, `author`, `created_at` + `updated_at`; 本文链接 is dropped, and so is a subgroup's old hand-written AI reading line above `## 文章目录`. Files already in the new format are left alone, so it is safe to rerun.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--dir-blogs` | str | `None` |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

JSON: `{"real_run", "scanned", "migrated": [{"path", "level"}]}`.

```console
$ ulblog migrate-metadata --verbose      # dry-run: list READMEs still in the old format
$ ulblog migrate-metadata --real-run
```

## `build`

Render every subgroup and blog with a VALID `blog_id` to `<repo>/tmp/blogs/<blog_id>/`: `index.html` (with the generated page header and AI reader link after the H1), `index.md` (the README minus its local link line; the build first writes that line into each source README), plus copied assets. `_plan.md` and other `.md` files are never copied. A real run deletes `tmp/blogs/` first. A duplicate ID, or an invalid one with `--skip-invalid=False`, exits `1`. Source and output dirs are not configurable here (use the Python API).

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--domain` | str | `$ULBLOG_R2_DOMAIN_NAME` |
| `--prefix` | str | `$ULBLOG_R2_PREFIX_NAME` |
| `--skip-invalid` | bool | `True` |
| `--workers` | int | `None` (`os.cpu_count()`; `1` is serial) |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

JSON: `{"real_run", "built": [{"md_path", "blog_id", "out_dir"}], "skipped": [{"md_path", "reason"}]}`.

```console
$ ulblog build --real-run --workers=1
```

## `publish`

Sync `tmp/blogs/` to `s3://<bucket>/<prefix>/` on R2: every `<blog_id>/` file with an allowed suffix, plus `index.md` (`text/markdown; charset=utf-8`). Upload only, never deletes; objects whose ETag equals the local MD5 are skipped. **Contacts R2 even in dry-run** (it lists remote objects), so it needs real credentials. Missing config exits `1` and names the variables.

| Arg / flag | Type | Default |
| :--- | :--- | :--- |
| `--bucket` | str | `$ULBLOG_R2_BUCKET_NAME` |
| `--prefix` | str | `$ULBLOG_R2_PREFIX_NAME` |
| `--domain` | str | `$ULBLOG_R2_DOMAIN_NAME` (only for URLs in output) |
| `--dir-built` | str | `None` (`<repo>/tmp/blogs`) |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

Credentials come from `ULBLOG_R2_ACCESS_KEY`, `ULBLOG_R2_SECRET_KEY`, `ULBLOG_R2_ENDPOINT`. JSON: `{"bucket", "prefix", "real_run", "uploaded": [{"local_path", "s3_key", "s3_url", "size", "content_type", "action"}], "skipped": [{"local_path", "s3_key", "s3_url", "etag"}]}`.

```console
$ mise exec -- ulblog publish --verbose --print-json=False
```

## `delete-orphans`

List (dry-run) or delete (`--real-run`) objects under `<prefix>/` on R2 that no longer exist in `tmp/blogs/`. Refuses with exit `2` if `tmp/blogs/` has no `index.html`, since an empty build would mark the whole bucket as orphans. Same arguments and flags as `publish`. Contacts R2 even in dry-run.

JSON: `{"bucket", "prefix", "real_run", "orphans": [key, ...], "deleted": [key, ...]}`.

```console
$ mise exec -- ulblog delete-orphans
```

## Typical pipeline

```console
$ ulblog migrate-metadata --real-run       # once, only if old-format READMEs remain
$ ulblog repair-blog-ids --real-run
$ mise exec -- ulblog update-subgroup --real-run
$ mise exec -- ulblog build --real-run
$ ulblog publish <keys...> --real-run
$ ulblog delete-orphans <keys...>            # review the orphans, then add --real-run
```

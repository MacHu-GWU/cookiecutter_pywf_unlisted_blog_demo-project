# ubdemo CLI reference (v0.1.1)

Entry point: `ubdemo = "cookiecutter_pywf_unlisted_blog_demo.cli:main"`, a python-fire class `Cli`. In a project venv run it as `.venv/bin/ubdemo`.

## Conventions

- **Help:** `ubdemo` with no arguments lists all groups and commands. `ubdemo -h` / `ubdemo --help` at the top level shows almost nothing (a python-fire quirk); `ubdemo <group> --help` and `ubdemo <cmd> --help` work.
- **Names:** fire accepts `repair-blog-ids` or `repair_blog_ids`, and `--real-run` or `--real_run`. Boolean flags: `--real-run` sets `True`, `--noverbose` or `--verbose=False` sets `False`.
- **Dry-run by default:** every command that changes files or R2 does nothing unless given `--real-run`.
- **Output:** single values print one line. Batch commands print a JSON report on stdout (`--print-json`, default `True`) and progress logs on stderr (`--verbose`, default `False`), so `ubdemo build 2>/dev/null | jq` works.
- **Defaults:** `--domain`, `--prefix`, `--bucket` fall back to `UBDEMO_R2_DOMAIN_NAME`, `UBDEMO_R2_PREFIX_NAME`, `UBDEMO_R2_BUCKET_NAME`, also loaded from `.env.cli` next to the package (in a source checkout). The `--dir-blogs` and `--dir-built` defaults are `<repo>/blogs` and `<repo>/tmp/blogs`.
- **Exit codes:** `0` success; `1` an error (printed as `{"error": ..., "message": ...}` JSON) or a failed `check`; `2` a duplicate `blog_id` (`repair-blog-ids`) or missing build artifacts (`delete-orphans`).

## Command tree

```text
ubdemo
├── list      groups | subgroups | blogs
├── check     groups | subgroups | blogs
├── init      group | subgroup | blog
├── new-blog-id        is-valid-blog-id     build-blog-url      log
├── repair-blog-ids    update-subgroup      generate-index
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
$ ubdemo list blogs
sample-group | 示例分组
  sample-group/sample-subgroup | 示例主题一
    sample-group/sample-subgroup/01-markdown-rendering-showcase | 示例文章一: Markdown 渲染特性一览
```

## `check groups | subgroups | blogs`

Validate every README at that level. Prints each failing path with its problems (such as `prop.topic: MISSING`), then a summary; exits `1` if any fail.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--dir-blogs` | str | `None` |

```console
$ ubdemo check blogs
All 1 blog(s) passed.
```

## `init group | subgroup | blog PATH`

Create `PATH/README.md`, with the folder name as H1. `PATH` is absolute, repo-relative (`blogs/...`), or relative to `blogs/`, and must be at depth 1 (group), 2 (subgroup), or 3 (blog) under the repo `blogs/` with valid folder names (blog folders start with a digit). Subgroup and blog get a new `blog_id`, `本文链接`, and today's date. Exits `1` if the README exists.

| Arg / flag | Applies to | Type | Default |
| :--- | :--- | :--- | :--- |
| `PATH` | all | str, positional | required |
| `--domain` | subgroup, blog | str | `$UBDEMO_R2_DOMAIN_NAME` |
| `--prefix` | subgroup, blog | str | `$UBDEMO_R2_PREFIX_NAME` |
| `--author` | blog | str | `UbdemoAuthor` |

```console
$ ubdemo init blog sample-group/sample-subgroup/02-next-post --author=Alice
Created: /path/to/repo/blogs/sample-group/sample-subgroup/02-next-post/README.md
```

## `new-blog-id`

Print a random `blog_id`.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--length` | int | `16` |

```console
$ ubdemo new-blog-id
CCDthTNVfJGbwMFi
```

## `is-valid-blog-id BLOG_ID`

Print `True` or `False` (length plus charset check).

| Arg / flag | Type | Default |
| :--- | :--- | :--- |
| `BLOG_ID` | str, positional | required |
| `--length` | int | `16` |

```console
$ ubdemo is-valid-blog-id abc
False
```

## `build-blog-url BLOG_ID`

Print the public URL.

| Arg / flag | Type | Default |
| :--- | :--- | :--- |
| `BLOG_ID` | str, positional | required |
| `--domain` | str | `$UBDEMO_R2_DOMAIN_NAME` |
| `--prefix` | str | `$UBDEMO_R2_PREFIX_NAME` |
| `--with-index-html` | bool | `True` (`False` ends the URL with `/`) |

```console
$ ubdemo build-blog-url xY8kP2mNqR4tWvZ7
https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/xY8kP2mNqR4tWvZ7/index.html
```

## `log PATH`

Parse one blog `.md` and print a JSON object with `status`, `raw`, `value`, `error` for `blog_id`, `h1`, `topic`, `author`, `update_at`, `link`. Exits `1` if the file cannot be read.

| Arg | Type | Default |
| :--- | :--- | :--- |
| `PATH` | str, positional | required |

```console
$ ubdemo log blogs/sample-group/sample-subgroup/01-markdown-rendering-showcase/README.md
```

## `repair-blog-ids`

Give every subgroup and blog without a VALID `blog_id` a new one, and rewrite `本文链接` to match. VALID IDs are never changed. A duplicate VALID ID aborts with exit `2` before any write.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--domain` | str | `$UBDEMO_R2_DOMAIN_NAME` |
| `--prefix` | str | `$UBDEMO_R2_PREFIX_NAME` |
| `--dir-blogs` | str | `None` |
| `--with-index-html` | bool | `True` |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

JSON: `{"real_run", "to_update": [{"path", "level", "blog_id": {"old","new"} | null, "link": {"old","new"} | null}], "summary": {"in_scope", "blog_id_generated", "link_updated", "unchanged"}}`.

```console
$ ubdemo repair-blog-ids                 # dry-run, shows what would change
$ ubdemo repair-blog-ids --real-run
```

## `update-subgroup`

Regenerate the `## 文章目录` section of subgroup READMEs from their blogs (blogs missing a VALID H1 or link are left out).

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--dir-blogs` | str | `None` |
| `--subgroups` | str (comma-separated `<group>/<subgroup>`) or list | `None` (all) |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

Names that match nothing are printed to stderr and listed in `unmatched`. JSON: `{"real_run", "updated", "unchanged", "unmatched", "items": [{"path", "blog_count", "changed"}]}`.

```console
$ ubdemo update-subgroup --subgroups=sample-group/sample-subgroup --real-run
```

## `generate-index`

Write a local markdown index, one line per blog with a VALID H1 and link: `- [title](url) | topic: ...`. Never published.

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--dir-blogs` | str | `None` |
| `--out` | str | `""` (writes `<repo>/tmp/blog-index.md`); `-` prints to stdout |

```console
$ ubdemo generate-index --out=-
```

## `build`

Render every subgroup and blog with a VALID `blog_id` to `<repo>/tmp/blogs/<blog_id>/index.html`, plus copied assets. A real run deletes `tmp/blogs/` first. A duplicate ID, or an invalid one with `--skip-invalid=False`, exits `1`. Source and output dirs are not configurable here (use the Python API).

| Flag | Type | Default |
| :--- | :--- | :--- |
| `--skip-invalid` | bool | `True` |
| `--workers` | int | `None` (`os.cpu_count()`; `1` is serial) |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

JSON: `{"real_run", "built": [{"md_path", "blog_id", "out_dir"}], "skipped": [{"md_path", "reason"}]}`.

```console
$ ubdemo build --real-run --workers=1
```

## `publish ACCESS_KEY SECRET_KEY ENDPOINT`

Sync `tmp/blogs/` to `s3://<bucket>/<prefix>/` on R2. Upload only, never deletes; objects whose ETag equals the local MD5 are skipped. **Contacts R2 even in dry-run** (it lists remote objects), so it needs real credentials. Missing credentials exit `1` with a hint.

| Arg / flag | Type | Default |
| :--- | :--- | :--- |
| `ACCESS_KEY` (`--access-key`) | str | required |
| `SECRET_KEY` (`--secret-key`) | str | required |
| `ENDPOINT` (`--endpoint`) | str, `https://<account_id>.r2.cloudflarestorage.com` | required |
| `--bucket` | str | `$UBDEMO_R2_BUCKET_NAME` |
| `--prefix` | str | `$UBDEMO_R2_PREFIX_NAME` |
| `--domain` | str | `$UBDEMO_R2_DOMAIN_NAME` (only for URLs in output) |
| `--dir-built` | str | `None` (`<repo>/tmp/blogs`) |
| `--real-run` | bool | `False` |
| `--verbose` | bool | `False` |
| `--print-json` | bool | `True` |

The credentials have no built-in env fallback; pass them from the environment (`UBDEMO_R2_ACCESS_KEY`, `UBDEMO_R2_SECRET_KEY`, `UBDEMO_R2_ENDPOINT` by convention). JSON: `{"bucket", "prefix", "real_run", "uploaded": [{"local_path", "s3_key", "s3_url", "size", "content_type", "action"}], "skipped": [{"local_path", "s3_key", "s3_url", "etag"}]}`.

```console
$ ubdemo publish --access-key="$UBDEMO_R2_ACCESS_KEY" --secret-key="$UBDEMO_R2_SECRET_KEY" --endpoint="$UBDEMO_R2_ENDPOINT" --verbose --print-json=False
```

## `delete-orphans ACCESS_KEY SECRET_KEY ENDPOINT`

List (dry-run) or delete (`--real-run`) objects under `<prefix>/` on R2 that no longer exist in `tmp/blogs/`. Refuses with exit `2` if `tmp/blogs/` has no `index.html`, since an empty build would mark the whole bucket as orphans. Same arguments and flags as `publish`. Contacts R2 even in dry-run.

JSON: `{"bucket", "prefix", "real_run", "orphans": [key, ...], "deleted": [key, ...]}`.

```console
$ ubdemo delete-orphans --access-key="$UBDEMO_R2_ACCESS_KEY" --secret-key="$UBDEMO_R2_SECRET_KEY" --endpoint="$UBDEMO_R2_ENDPOINT"
```

## Typical pipeline

```console
$ ubdemo repair-blog-ids --real-run
$ ubdemo update-subgroup --real-run
$ ubdemo build --real-run
$ ubdemo publish <keys...> --real-run
$ ubdemo delete-orphans <keys...>            # review the orphans, then add --real-run
```

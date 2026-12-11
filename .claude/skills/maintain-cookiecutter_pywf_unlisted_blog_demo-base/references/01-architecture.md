---
description: "The module dependency graph of cookiecutter_pywf_unlisted_blog_demo, the three-level content model, the tri-state parse model, and how the pipeline modules connect. Read when deciding which module a change belongs in, or when tracing a CLI command to its implementation."
---

# Architecture

---

## 1. Content model

- `blogs/<group>/<subgroup>/<NN-slug>/README.md`, exactly three levels (`scanner.py`: `list_groups`, `list_subgroups`, `list_blogs`).
- Group and subgroup folder names match `[A-Za-z0-9-]+`; blog folder names must also start with a digit (`scanner.py`: `_VALID_FOLDER_NAME_RE`, `_VALID_BLOG_FOLDER_NAME_RE`).
- **Group** (`models.GroupDoc`): H1 and body only. No `blog_id`, never built.
- **Subgroup** (`models.SubGroupDoc`): front matter `blog_id`, H1, blockquote (`主题`, `更新时间`, `本文链接`), body, and `## 文章目录` (`constants.INDEX_PAGE_TOC_HEADING`) as the last section. Built and published.
- **Blog** (`models.BlogDoc`): front matter `blog_id`, H1, blockquote (`主题`, `作者`, `更新时间`, `本文链接`), body. Built and published.

---

## 2. Tri-state parsing, and the emitter round trip

- `parser.parse_group` / `parse_subgroup` / `parse_blog` never raise. Each field is a `models.DocField` with `status` MISSING, INVALID or VALID, plus `raw`, `value` and `error`. `ubdemo log <path>` prints them.
- `emitter.emit_group` / `emit_subgroup` / `emit_blog` render a doc back to markdown through `templates/*.jinja` (these templates produce markdown, not HTML).
- **Round trip:** `emit(parse(text)) == text` for every well-formed README. `repair.py` and `update_subgroup.py` rely on it: they parse, replace one field with `model_copy`, and emit. `tests/test_emitter.py` checks it on fixtures and on the sample content in `blogs/`.

---

## 3. Module graph

Arrows read "imports". Leaves at the bottom.

```text
cli ─┬─ api (re-exports only)
     ├─ init ──────────── emitter, models, utils
     ├─ repair ────────── emitter, parser, scanner, utils, logger, paths, models
     ├─ update_subgroup ─ emitter, parser, scanner, logger, constants, models
     ├─ builder ───────── renderer, scanner, logger, paths, constants, models
     ├─ publisher ─────── logger, paths, constants   (boto3 client injected by cli)
     ├─ config ────────── constants                  (Config.load() reads env vars)
     └─ defaults ──────── scanner, paths
scanner ── parser, models, paths
parser ─── models, constants
leaves: constants, models, paths, utils, logger, renderer (markdown + pygments + static/)
```

- `cli.py` is a python-fire class `Cli` with sub-groups `ListCli`, `CheckCli`, `InitCli`; `main()` is the console script `ubdemo`. It parses arguments, builds the boto3 client (`_build_r2_s3_client`), and calls one function per command. Keep logic out of it: `cli.py` is excluded from coverage.
- `config.py`: `Config` holds bucket, domain, prefix and the three R2 credentials; `Config.load(**overrides)` reads the env vars named in `constants.EnvVarNameEnum` (field names equal member names), and `require_link()` / `require_r2()` raise `ConfigError` naming the missing variables. `cli.py` maps `ConfigError` to an exit with a message.
- `defaults.py` resolves CLI paths (`resolve_group_path` and friends) that may be absolute, repo-relative or `blogs/`-relative.
- `logger.py` is a small stdlib wrapper (`BlogLogger.info`, `ruler`, `disabled`) that writes to stderr, so stdout stays a clean JSON channel.

---

## 4. Pipeline

| Step | Function | Writes |
| :--- | :--- | :--- |
| assign IDs, fix links | `repair.repair_blog_ids` | subgroup and blog `README.md` |
| regenerate 文章目录 | `update_subgroup.update_all_subgroups` | subgroup `README.md` |
| build | `builder.build_all_blogs` | `tmp/blogs/<blog_id>/` (cleared first) |
| upload | `publisher.publish_all_blogs` | R2, put only |
| clean up | `publisher.delete_r2_orphans` | R2, delete only |

Every step takes `real_run=False` by default and returns a report dataclass that the CLI dumps as JSON. `builder.build_all_blogs` renders with a `ProcessPoolExecutor`; pass `workers=1` in tests and when debugging.

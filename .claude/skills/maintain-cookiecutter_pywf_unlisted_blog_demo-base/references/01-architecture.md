---
description: "The module dependency graph of cookiecutter_pywf_unlisted_blog_demo, the three-level content model and its YAML front matter, the tri-state parse model, the generated page header, and how the pipeline modules connect. Read when deciding which module a change belongs in, or when tracing a CLI command to its implementation."
---

# Architecture

---

## 1. Content model

- `blogs/<group>/<subgroup>/<NN-slug>/README.md`, exactly three levels (`scanner.py`: `list_groups`, `list_subgroups`, `list_blogs`).
- Group and subgroup folder names match `[A-Za-z0-9-]+`; blog folder names must also start with a digit (`scanner.py`: `_VALID_FOLDER_NAME_RE`, `_VALID_BLOG_FOLDER_NAME_RE`).
- **Group** (`models.GroupDoc`): H1 and body only. No front matter, no `blog_id`, never built.
- **Subgroup** (`models.SubGroupDoc`): YAML front matter (`metadata`: `blog_id`, `description`, `created_at`, `updated_at`), H1, body, and `## 文章目录` (`constants.INDEX_PAGE_TOC_HEADING`) as the last section. Built and published.
- **Blog** (`models.BlogDoc`): YAML front matter (`metadata`: `blog_id`, `description`, `author`, `created_at`, `updated_at`), H1, body. Built and published.
- `constants.MetadataKeyEnum` is the key set and the emit order. Every structured field is in the front matter; the markdown after the H1 is only the author's body. The public link is always **derived**, never read back: `utils.build_blog_url` / `build_blog_md_url` compute it from `blog_id` + `Config` domain and prefix, at update-subgroup time (TOC entries) and build time (page header, AI reader prompts). The local link line (`local_link.py`) is a copy for people: `🔗 <url> <!-- local-link -->` (`constants.LOCAL_LINK_PREFIX` / `LOCAL_LINK_MARKER`) right below the H1 of the source README, one blank line on each side. It is in the body, not the front matter, because markdown previewers (QLMarkdown, VS Code) render front matter values as plain text, never as links. `sync_local_link` writes it with a text-level edit (`set_local_link`), and `build_all_blogs` calls it on every buildable page before rendering (dry run: listed in `BuildReport.link_updated`, nothing written). `build_one_blog` runs `strip_local_link` on the source before rendering `index.html` and writing `index.md`, so nothing published carries it (`index.md` is the source minus that line, not a byte copy). Being body text, it survives emitter write-backs (repair, update-subgroup) with no special handling; `parser._build_body` ignores it when deciding whether a body is empty (MISSING), but keeps the text.

---

## 2. Tri-state parsing, and the emitter round trip

- `parser.parse_group` / `parse_subgroup` / `parse_blog` never raise. The front matter is read with `yaml.safe_load`. Each field is a `models.DocField` with `status` MISSING, INVALID or VALID, plus `raw`, `value` and `error`. `ulblog log <path>` prints them. A body containing `constants.AI_READER_BASE_URL` is INVALID (value kept). A front matter block that is not a YAML mapping makes every metadata field INVALID; `parser.frontmatter_error` reports it, and every writer (repair, update-subgroup) skips such a file instead of re-emitting it, because the emit would drop the author's fields.
- `emitter.emit_group` / `emit_subgroup` / `emit_blog` render a doc back to markdown through `templates/*.jinja` (these templates produce markdown, not HTML). `emitter._build_frontmatter` writes keys in `MetadataKeyEnum` order: `blog_id` bare (always present, `blog_id:` when empty), other values JSON-quoted; an INVALID field is written back as its quoted `raw`, a MISSING one is left out.
- **Round trip:** `emit(parse(text)) == text` for every well-formed README. `repair.py` and `update_subgroup.py` rely on it: they parse, replace one field with `model_copy`, and emit. `tests/test_emitter.py` checks it on fixtures and on the sample content in `blogs/`.

---

## 3. Module graph

Arrows read "imports". Leaves at the bottom.

```text
cli ─┬─ api (re-exports only)
     ├─ init ──────────── emitter, models, utils
     ├─ repair ────────── emitter, parser, scanner, utils, logger, paths, models
     ├─ update_subgroup ─ emitter, parser, scanner, utils, logger, models
     ├─ builder ───────── renderer, page, ai_reader, update_subgroup (select_toc_blogs),
     │                    local_link, llms_txt, scanner, utils, logger, paths, constants, models
     ├─ publisher ─────── logger, paths, constants   (boto3 client injected by cli)
     ├─ config ────────── constants                  (Config.load() reads env vars)
     └─ defaults ──────── scanner, paths
scanner ──── parser, models, paths
parser ───── models, constants
emitter ──── models, constants (+ templates/)
ai_reader ── models, constants
page ─────── constants
utils ────── constants
leaves: constants, models, paths, logger, renderer (markdown + pygments + static/)
```

- `page.py` builds everything the builder adds around the author's markdown: `PageSpec` (picklable, built in the main process by `builder._make_spec`), `render_page_header_html` (the page info widget: info rows, the AI reader row, chip buttons), `render_share_text` (the H1 plus the same rows as markdown, the value of the `Copy share text` button) and `render_head_html` (`rel="alternate"` to `index.md`, `<meta name="description">`); the renderer splices them in after the H1.
- `ai_reader.py` builds the chatbot deep links: `AI_READER_BASE_URL` + the prompt, encoded like JS `encodeURIComponent`. The prompt templates are in `constants.py`. A blog prompt names its own `index.md`; a subgroup prompt lists the `index.md` of the posts `update_subgroup.select_toc_blogs` picks, the same selection as the 文章目录.
- `llms_txt.py` writes the local search index of the `ulblog-search` skill: `write_llms_txt` scans `blogs/` and writes `llms.txt` (one line per subgroup) and `llms-full.txt` (subgroups with their posts indented) into `default_dir_llms_txt(dir_blogs)`, i.e. `<project>/.claude/skills/ulblog-search/`. A line is `- <blog_id> <H1> | <description>` (`|`, because H1s often hold a colon); the URL template is written once in the header. A group has no `blog_id`, so it gets no line; the order is the scan order. Only changed files are written, so a second build reports nothing.

- `cli.py` is a python-fire class `Cli` with sub-groups `ListCli`, `CheckCli`, `InitCli`; `main()` is the console script `ulblog`. It parses arguments, builds the boto3 client (`_build_r2_s3_client`), and calls one function per command. Keep logic out of it: `cli.py` is excluded from coverage.
- `config.py`: `Config` holds bucket, domain, prefix and the three R2 credentials; `Config.load(**overrides)` reads the env vars named in `constants.EnvVarNameEnum` (field names equal member names), and `require_link()` / `require_r2()` raise `ConfigError` naming the missing variables. `cli.py` maps `ConfigError` to an exit with a message.
- `defaults.py` resolves CLI paths (`resolve_group_path` and friends) that may be absolute, repo-relative or `blogs/`-relative.
- `logger.py` is a small stdlib wrapper (`BlogLogger.info`, `ruler`, `disabled`) that writes to stderr, so stdout stays a clean JSON channel.

---

## 4. Pipeline

| Step | Function | Writes |
| :--- | :--- | :--- |
| assign missing IDs | `repair.repair_blog_ids` | subgroup and blog `README.md` (only `blog_id`; needs no domain or prefix) |
| regenerate 文章目录 | `update_subgroup.update_all_subgroups(domain, prefix)` | subgroup `README.md` |
| build | `builder.build_all_blogs(domain, prefix)` | `tmp/blogs/<blog_id>/index.html`, `index.md`, assets (cleared first); the local link line of each README; `.claude/skills/ulblog-search/llms.txt` and `llms-full.txt` |
| upload | `publisher.publish_all_blogs` | R2, put only |
| clean up | `publisher.delete_r2_orphans` | R2, delete only |

Every step takes `real_run=False` by default and returns a report dataclass that the CLI dumps as JSON. `builder.build_all_blogs` renders with a `ProcessPoolExecutor`; pass `workers=1` in tests and when debugging.

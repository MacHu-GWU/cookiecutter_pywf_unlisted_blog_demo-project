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
- **Blog** (`models.BlogDoc`): YAML front matter (`metadata`: `blog_id`, `description`, `author`, `created_at`, `updated_at`, optional `draft`), H1, body. Built and published unless it is a draft.
- **Draft** (`draft: true`, `models.BlogMetadata.draft` / `is_draft`): absent means VALID `False`, so it is never a `check` problem; the emitter writes the key only when it is `true`. A draft gets a `blog_id` from repair and is checked, but is not built (`BuildReport.drafts`), gets no local link line, and is left out of `update_subgroup.select_toc_blogs` (so of the 文章目录 and the subgroup AI reader prompt) and of `llms.txt`.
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
     ├─ builder ───────── renderer, page, ai_reader, update_subgroup (select_toc_blogs,
     │                    build_toc_links), build_manifest, local_link, llms_txt,
     │                    search_page, emitter,
     │                    parser, scanner, utils, logger, paths, constants, models
     ├─ publisher ─────── build_manifest, parser, logger, paths, constants
     │                    (boto3 client injected by cli)
     ├─ freshness ─────── parser, local_link, models   (runs git in a subprocess)
     ├─ config ────────── constants                  (Config.load() reads env vars)
     └─ defaults ──────── scanner, paths
scanner ──────── parser, models, paths
parser ───────── models, constants
emitter ──────── models, constants (+ templates/)
ai_reader ────── models, constants
page ─────────── constants, models
llms_txt ─────── scanner, constants
search_page ──── scanner, renderer, local_link, utils, constants (+ static/search.*)
build_manifest ─ utils (is_copyable_asset)
local_link ───── constants, utils
utils ────────── constants
leaves: constants, models, paths, logger, renderer (markdown + pygments + static/)
```

- `page.py` builds everything the builder adds around the author's markdown: `PageSpec` (picklable, built in the main process by `builder._make_spec`), `render_page_header_html` (the page info widget: info rows, the AI reader row, chip buttons), `render_share_text` (the H1 plus the same rows as markdown, the value of the `Copy share text` button) and `render_head_html` (`rel="alternate"` to `index.md`, `<meta name="description">`, Open Graph `og:title` / `og:description` / `og:type=article` / `og:url`, the page's own URL); the renderer splices them in after the H1. `PageSpec.toc` (subgroup only) is the 文章目录 the builder renders in place of the README's (`builder._render_toc`), from `update_subgroup.build_toc_links`, the same selection as the AI reader prompt; so a subgroup's `index.md` can differ from its README in that section, while a blog's `index.md` is still the README minus the local link line. The renderer adds the mermaid.js script only to a page that has a mermaid block.
- `ai_reader.py` builds the chatbot deep links: `AI_READER_BASE_URL` + the prompt, encoded like JS `encodeURIComponent`. The prompt templates are in `constants.py`. A blog prompt names its own `index.md`; a subgroup prompt lists the `index.md` of the posts `update_subgroup.select_toc_blogs` picks, the same selection as the 文章目录.
- `search_page.py` writes the private search page, the one page that lists every other page (see `02-core-invariants.md`). Only when `ULBLOG_SEARCH_SLUG` is set: `builder` validates the slug (`is_valid_search_slug`: 20 characters of the `blog_id` charset) before anything is written, then after rendering `collect_search_entries` gathers every published page (subgroups and non-draft posts with a VALID `blog_id` and H1; title, description, folder names, source path and URLs only: the body is deliberately left out, measured at about 0.6 MB per 1000 posts without it against about 25 MB with it, which would pass the 5 MB object limit within a few hundred posts) and `write_search_page` writes `<dir_built>/<slug>/index.html`: the index as JSON in a `<script type="application/json">` (every `<` escaped), plus `static/search.css` and `static/search.js` inlined. The search runs in the browser: lowercase substring matching (no Chinese segmentation needed), AND over whitespace terms, a CJK term with no exact hit falls back to "all its character pairs appear"; weights id > title > description > folder names; the table shows the description under each title. UI: `/` focuses the box, a dropdown of the top 8 (↑↓, Enter opens, Cmd/Ctrl+Enter in a new tab), and a type-as-you-search table (source path linking to GitHub via `ULBLOG_GITHUB_REPO_URL`, title linking to the page, `blog_id`, each with a copy button). The slug is masked in logs (a real publish prints the full URL once, at the end); the manifest stores only its SHA-256 (`build_manifest.hash_search_slug`).
- `llms_txt.py` writes the local search index of the `ulblog-search` skill: `write_llms_txt` scans `blogs/` and writes `llms.txt` (one line per subgroup) and `llms-full.txt` (subgroups with their posts indented) into `default_dir_llms_txt(dir_blogs)`, i.e. `<project>/.claude/skills/ulblog-search/`. A line is `- <blog_id> <H1> | <description>` (`|`, because H1s often hold a colon); the URL template is written once in the header. A group has no `blog_id`, so it gets no line; the order is the scan order. Only changed files are written, so a second build reports nothing.

- `build_manifest.py`: a real build writes `manifest_path(dir_built)` = `<dir_built>-manifest.json` (`tmp/build/blogs-manifest.json`), next to the output, never inside it, holding `domain`, `prefix`, `fingerprint_sources(dir_blogs)` (SHA-256 over path, size and mtime of every `README.md` and copyable asset; `_plan.md` is ignored; only `stat`, no reads) and the skipped and draft paths. `check_build_is_fresh` raises `StaleBuildError` on no manifest, another domain or prefix, or a changed fingerprint.
- `freshness.py`: `collect_date_problems(metadata, today=None)` (an error in `check subgroups` / `check blogs`: `updated_at` before `created_at`, or a date in the future) and `find_stale_updated_at(dir_blogs)` (a warning in `check blogs`: a blog README whose body differs from git `HEAD` while `updated_at` does not; empty outside a git work tree).
- `utils.is_copyable_asset` decides which source files are copied next to a page (and fingerprinted); it moved here from `builder.py` so `build_manifest.py` can use it without importing the builder.

- `cli.py` is a python-fire class `Cli` with sub-groups `ListCli`, `CheckCli`, `InitCli`; `main()` is the console script `ulblog`. It parses arguments, builds the boto3 client (`_build_r2_s3_client`), and calls one function per command. Keep logic out of it: `cli.py` is excluded from coverage.
- `config.py`: `Config` holds bucket, domain, prefix and the three R2 credentials; `Config.load(**overrides)` reads the env vars named in `constants.EnvVarNameEnum` (field names equal member names), and `require_link()` / `require_r2()` raise `ConfigError` naming the missing variables. `cli.py` maps `ConfigError` to an exit with a message.
- `defaults.py` resolves CLI paths (`resolve_group_path` and friends) that may be absolute, repo-relative or `blogs/`-relative.
- `logger.py` is a small stdlib wrapper (`BlogLogger.info`, `ruler`, `disabled`) that writes to stderr, so stdout stays a clean JSON channel.

---

## 4. Pipeline

| Step | Function | Writes |
| :--- | :--- | :--- |
| assign missing IDs | `repair.repair_blog_ids` | subgroup and blog `README.md` (only MISSING `blog_id`; INVALID or duplicate raises before any write; needs no domain or prefix) |
| regenerate 文章目录 | `update_subgroup.update_all_subgroups(domain, prefix)` | subgroup `README.md` |
| check | `scanner.collect_doc_problems`, `freshness.*` (via `ulblog check`) | nothing |
| build | `builder.build_all_blogs(domain, prefix)` | `tmp/build/blogs/<blog_id>/index.html`, `index.md`, assets (cleared first); the local link line of each README; `.claude/skills/ulblog-search/llms.txt` and `llms-full.txt`; `tmp/build/blogs-manifest.json` |
| upload | `publisher.publish_all_blogs(..., dir_blogs=None)` | R2, put only; with `dir_blogs`, refuses a stale build |
| clean up | `publisher.delete_r2_orphans(..., dir_blogs=None)` | R2, delete only; with `dir_blogs`, refuses a stale build, a build with skipped pages, or an orphan still named in a non-draft README |

The CLI always passes `dir_blogs` (default `blogs/`) to publish and delete-orphans and exits 2 on a refusal. `ulblog-build-real-run` chains repair → update-subgroup → check-all → build.

Every step takes `real_run=False` by default and returns a report dataclass that the CLI dumps as JSON. Concurrency, and why each kind:

- `builder.build_all_blogs` renders with a `ProcessPoolExecutor`: Markdown parsing and Pygments are CPU bound and hold the GIL. Each worker renders one page, writes `index.html` / `index.md`, copies its assets, and hashes every file it writes (MD5, the R2 ETag); it returns them in `BuiltBlog.objects`. The main process collects the records (the process pool's return values are the channel, so no per-worker files), hashes the files it writes itself (`_vendor/` mermaid.js, the search page), and writes them all into the build manifest as `BuiltObject(key, source, blog_id, md5, size)`, sorted by source path.
- `publisher.publish_all_blogs` (`DEFAULT_PUBLISH_WORKERS` threads): stage 1 runs one `_fetch_remote_etag_map` (ListObjectsV2) while `_local_files_from_manifest` takes the MD5s from the manifest without reading any file (the output must hold exactly the listed files, else `StaleBuildError`; with no `dir_blogs` there is no manifest and a thread pool hashes instead); stage 2, in the main thread only, turns each file into a skip / create / update with `_plan_one_file`; stage 3 runs `_put_one_file` in a `ThreadPoolExecutor`, logging `⬆️ [i/n] <key>` in completion order. Then `_log_summary` prints, under a `=` ruler, one block per source README in `blogs/` folder order (`<source>  →  <blog_id>/`, then its created / updated files), the vendor file and the search page last, and the counts; unchanged files are only counted. The search slug is masked everywhere (`mask_search_slug`), in the CLI JSON too, with one exception: a real run ends with `🔎 search page: <full URL>` for the user who runs it (agents only run the dry run).
- Pass `workers=1` in tests and when debugging; `test_threaded_and_serial_runs_give_the_same_report` keeps the two modes equal.

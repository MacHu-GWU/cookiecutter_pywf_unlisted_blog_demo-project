---
description: "The layered module map of cookiecutter_pywf_unlisted_blog_demo (numbered mXY_ modules in seven layers) and its import rule, the real import graph, the three-level content model and its YAML front matter, the tri-state parse model, the pipeline with its concurrency, and how to add a module. Read when deciding which module a change belongs in, when adding a module, or when tracing a CLI command to its implementation."
---

# Architecture

---

## 1. Content model

- `blogs/<group>/<subgroup>/<NN-slug>/README.md`, exactly three levels (`m31_scanner.py`: `list_groups`, `list_subgroups`, `list_blogs`; `iter_page_readmes` yields every subgroup and blog README as `(PageKindEnum, path)`).
- Group and subgroup folder names match `[A-Za-z0-9-]+`; blog folder names must also start with a digit (`m14_files.py`: `_VALID_FOLDER_NAME_RE`, `_VALID_BLOG_FOLDER_NAME_RE`).
- **Group** (`m11_models.GroupDoc`): H1 and body only. No front matter, no `blog_id`, never built.
- **Subgroup** (`m11_models.SubGroupDoc`): YAML front matter (`metadata`: `blog_id`, `description`, `created_at`, `updated_at`), H1, body, and `## 文章目录` (`constants.INDEX_PAGE_TOC_HEADING`) as the last section. Built and published.
- **Blog** (`m11_models.BlogDoc`): YAML front matter (`metadata`: `blog_id`, `description`, `author`, `created_at`, `updated_at`, optional `draft`), H1, body. Built and published unless it is a draft.
- **Draft** (`draft: true`, `m11_models.BlogMetadata.draft` / `is_draft`): absent means VALID `False`, so it is never a `check` problem; the emitter writes the key only when it is `true`. A draft gets a `blog_id` from repair and is checked, but is not built (`BuildReport.drafts`), gets no local link line, and is left out of `m52_toc.select_toc_blogs` (so of the 文章目录 and the subgroup AI reader prompt) and of `llms.txt`.
- `constants.MetadataKeyEnum` is the key set and the emit order. Every structured field is in the front matter; the markdown after the H1 is only the author's body. The public link is always **derived**, never read back: `m13_urls.build_blog_url` / `build_blog_md_url` compute it from `blog_id` + `Config` domain and prefix, at update-subgroup time (TOC entries) and build time (page header, AI reader prompts).
- **The local link line** is a copy of that link for people: `🔗 <url> <!-- local-link -->` (`constants.LOCAL_LINK_PREFIX` / `LOCAL_LINK_MARKER`) right below the H1 of the source README, one blank line on each side. It is in the body, not the front matter, because markdown previewers (QLMarkdown, VS Code) render front matter values as plain text, never as links. The text operations are pure (`m22_local_link.py`: `format_local_link_line`, `read_blog_id`, `set_local_link`, `strip_local_link`); `m65_local_link_sync.sync_local_link` applies them to one file, and `build_all_blogs` calls it on every buildable page before rendering (dry run: listed in `BuildReport.link_updated`, nothing written). `m66_build_worker.build_one_blog` runs `strip_local_link` on the source before rendering `index.html` and writing `index.md`, so nothing published carries it (`index.md` is the source minus that line, not a byte copy). Being body text, it survives emitter write-backs (repair, update-subgroup) with no special handling; `m23_parser._build_body` ignores it when deciding whether a body is empty (MISSING), but keeps the text.
- **The front matter block** is found in one place, `m21_frontmatter.find_frontmatter_close`: the first line is `---` and the closing `---` comes within `FRONTMATTER_SEARCH_LIMIT` (50) lines, else there is no front matter. The parser, the local link line and the renderer (`strip_frontmatter`) all use it, so they always agree on where the body starts.

---

## 2. Tri-state parsing, and the emitter round trip

- `m23_parser.parse_group` / `parse_subgroup` / `parse_blog` never raise. The front matter is read with `yaml.safe_load`. Each field is an `m11_models.DocField` with `status` MISSING, INVALID or VALID, plus `raw`, `value` and `error`. `ulblog log <path>` prints them. A body containing `constants.AI_READER_BASE_URL` is INVALID (value kept). A front matter block that is not a YAML mapping makes every metadata field INVALID; `m23_parser.frontmatter_error` reports it, and every writer (repair, update-subgroup) skips such a file instead of re-emitting it, because the emit would drop the author's fields.
- `m11_models.collect_doc_problems` / `all_doc_field_valid` walk a doc for non-VALID fields; `m11_models.valid_field(value, raw=None)` builds the VALID field a write-back sets.
- `m24_emitter.emit_group` / `emit_subgroup` / `emit_blog` render a doc back to markdown through `templates/*.jinja` (these templates produce markdown, not HTML). `m24_emitter._build_frontmatter` writes keys in `MetadataKeyEnum` order: `blog_id` bare (always present, `blog_id:` when empty), other values JSON-quoted; an INVALID field is written back as its quoted `raw`, a MISSING one is left out.
- **Round trip:** `emit(parse(text)) == text` for every well-formed README. `m25_rewrite.py` relies on it: `replace_blog_id(text, kind, blog_id)` and `replace_subgroup_toc(text, toc)` parse, replace one field with `model_copy`, and emit. Repair, update-subgroup and the build worker all go through these two functions. `tests/test_m24_emitter.py` checks the round trip on fixtures and on the sample content in `blogs/`.

---

## 3. Layers and modules

Modules are named `mXY_<name>.py`: `X` is the layer, `Y` the order inside it. **Import rule:** a numbered module imports only lower-numbered modules plus the infrastructure modules `constants`, `paths` and `logger`; only `cli` and `api` read `config`; no two modules share a number. So the file order is the dependency order. `tests/test_api.py::test_module_layering` enforces it with an AST walk over every relative import.

Infrastructure (unnumbered, keep their names):

- `constants.py`: every fixed value (charset, file names, labels, prompt templates, `EnvVarNameEnum`, the seed values `DEFAULT_SITE_TITLE` / `DEFAULT_AUTHOR`, robots and referrer meta, search slug, manifest and llms.txt names). Imports nothing.
- `paths.py`: `path_enum` (repo, `blogs/`, `tmp/build/blogs/`). `logger.py`: `BlogLogger` (`info`, `ruler`, `disabled`), a stdlib wrapper that writes to stderr so stdout stays a clean JSON channel.
- `config.py`: `Config` holds bucket, domain, prefix, the three R2 credentials, and the optional search slug and GitHub repo URL; `Config.load(**overrides)` reads the env vars named in `constants.EnvVarNameEnum` (field names equal member names), and `require_link()` / `require_r2()` raise `ConfigError` naming the missing variables.
- `api.py`: re-exports only, in layer order. `cli.py`: a python-fire class `Cli` with sub-groups `ListCli`, `CheckCli`, `InitCli`; `main()` is the console script `ulblog`. It reads `Config`, builds the boto3 client (`_build_r2_s3_client`), calls one function per command, and maps `ConfigError` and the refusals to exit codes. Keep logic out of it: `cli.py` is excluded from coverage.

| Layer | Module | Responsibility | I/O |
| :--- | :--- | :--- | :--- |
| L1 primitives | `m11_models` | pydantic tri-state models, `valid_field`, `all_doc_field_valid`, `collect_doc_problems`, `PageKindEnum` | none |
| | `m12_ids` | `blog_id` and search slug: `new_blog_id`, `is_valid_blog_id`, `is_valid_search_slug`, `INVALID_SEARCH_SLUG_MESSAGE`, `hash_search_slug`, `mask_search_slug`, `find_duplicates` | none |
| | `m13_urls` | `build_blog_url`, `build_blog_md_url`, `key_to_url`, `github_source_url` | none |
| | `m14_files` | folder name rules, `is_copyable_asset`, `md5_of_bytes`, `hash_file` | reads a file to hash it |
| | `m15_cli_args` | CLI argument normalization: `resolve_group_path` and friends (absolute, repo-relative or `blogs/`-relative), `normalize_str_list` | none |
| L2 document text | `m21_frontmatter` | `find_frontmatter_close`, `FRONTMATTER_SEARCH_LIMIT`, `strip_frontmatter` | none |
| | `m22_local_link` | the local link line as pure text operations | none |
| | `m23_parser` | markdown text to tri-state docs; never raises | none |
| | `m24_emitter` | docs back to markdown (Jinja templates) | bundled templates |
| | `m25_rewrite` | parse, change one field, emit: `replace_blog_id`, `replace_subgroup_toc` | none |
| L3 local read | `m31_scanner` | scan `blogs/`: `list_groups` / `list_subgroups` / `list_blogs` and their result models, `iter_page_readmes` | reads `blogs/` |
| L4 checks | `m41_check` | the rules of `ulblog check`: `collect_date_problems`, `DocCheck`, `check_groups` / `check_subgroups` / `check_blogs` (the CLI only prints them) | none |
| | `m42_git_freshness` | `find_stale_updated_at`: body changed against git `HEAD`, `updated_at` did not | runs git, reads `blogs/` |
| L5 page artifacts | `m51_ai_reader` | AI reader deep links and prompts | none |
| | `m52_toc` | `select_toc_blogs`, `build_toc_links` (page URLs, the 文章目录), `build_toc_articles` (`index.md` URLs, the subgroup AI reader list) | none |
| | `m53_page` | `PageSpec`, `make_page_spec`, page header, share text, `<head>` tags | none |
| | `m54_renderer` | markdown to one self-contained HTML page | bundled static files |
| | `m55_search_page` | the owner's private search page | reads `blogs/`, writes the build output |
| | `m56_llms_txt` | the local `llms.txt` / `llms-full.txt` | reads `blogs/`, writes the skill folder |
| L6 local write pipeline | `m61_build_manifest` | `BuildManifest`, `BuiltObject`, `fingerprint_sources`, `check_build_is_fresh` | reads `blogs/` (stat), reads and writes the manifest |
| | `m62_init` | `init_group` / `init_subgroup` / `init_blog` | writes `blogs/` |
| | `m63_repair` | `repair_blog_ids` (`DocLevelEnum` is an alias of `PageKindEnum`) | reads and writes `blogs/` |
| | `m64_update_subgroup` | `update_all_subgroups` | reads and writes `blogs/` |
| | `m65_local_link_sync` | `sync_local_link`: the local link line of one file | reads and writes `blogs/` |
| | `m66_build_worker` | `BuiltBlog`, `build_one_blog`: the process-pool worker that renders one page | reads `blogs/`, writes the build output |
| | `m67_builder` | `build_all_blogs`: classify, render in a pool, vendor file, search page, llms.txt, manifest | reads and writes `blogs/`, writes the build output |
| L7 cloud I/O | `m71_r2` | thin R2 helpers: `guess_content_type`, `IMMUTABLE_CACHE_CONTROL`, `list_remote_etags`, `put_object_with_md5`, `delete_keys` | R2 |
| | `m72_publisher` | `publish_all_blogs`, `delete_r2_orphans`, the build guards, the reports and the summary log | reads the build output, R2 |

Each module's docstring opens with its `Layer:` and `I/O:` line; keep the table and those lines in agreement.

---

## 4. Import graph

Derived from the code (relative imports only; `[+ ...]` are the infrastructure modules). Regenerate it with a short AST walk over `cookiecutter_pywf_unlisted_blog_demo/*.py` whenever a module is added or its imports change.

```text
m11_models           (nothing)
m12_ids              [+ constants]
m13_urls             [+ constants]
m14_files            [+ constants]
m15_cli_args         m14_files                                      [+ paths]
m21_frontmatter      [+ constants]
m22_local_link       m12_ids, m21_frontmatter                       [+ constants]
m23_parser           m11_models, m12_ids, m21_frontmatter,
                     m22_local_link                                 [+ constants]
m24_emitter          m11_models                                     [+ constants, templates/]
m25_rewrite          m11_models, m23_parser, m24_emitter
m31_scanner          m11_models, m14_files, m23_parser              [+ constants, paths]
m41_check            m11_models, m31_scanner
m42_git_freshness    m22_local_link, m23_parser                     [+ constants]
m51_ai_reader        m11_models                                     [+ constants]
m52_toc              m11_models, m13_urls, m31_scanner              [+ logger]
m53_page             m11_models, m13_urls, m51_ai_reader            [+ constants]
m54_renderer         m21_frontmatter                                [+ constants, static/]
m55_search_page      m12_ids, m13_urls, m31_scanner                 [+ constants, static/search.*]
m56_llms_txt         m31_scanner                                    [+ constants]
m61_build_manifest   m12_ids, m14_files                             [+ constants]
m62_init             m11_models, m12_ids, m24_emitter               [+ constants]
m63_repair           m11_models, m12_ids, m23_parser, m25_rewrite,
                     m31_scanner                                    [+ logger, paths]
m64_update_subgroup  m23_parser, m25_rewrite, m31_scanner, m52_toc  [+ constants, logger]
m65_local_link_sync  m13_urls, m22_local_link
m66_build_worker     m14_files, m22_local_link, m25_rewrite, m53_page,
                     m54_renderer, m61_build_manifest               [+ constants]
m67_builder          m11_models, m12_ids, m14_files, m31_scanner, m52_toc,
                     m53_page, m55_search_page, m56_llms_txt,
                     m61_build_manifest, m65_local_link_sync,
                     m66_build_worker                               [+ constants, logger, paths]
m71_r2               (nothing; boto3 client injected)
m72_publisher        m12_ids, m13_urls, m14_files, m23_parser,
                     m61_build_manifest, m71_r2                     [+ constants, logger, paths]

constants (nothing)   paths (nothing)   logger: paths   config: constants
cli: api, config, constants, paths, m11, m12, m13, m15, m23, m41, m42, m61,
     m62, m63, m64, m67, m72
api: every module above (re-exports only)
```

---

## 5. Module notes

- `m53_page.py` builds everything the build adds around the author's markdown: `PageSpec` (picklable, built in the main process by `make_page_spec`, called from `m67_builder._classify_blogs`), `render_page_header_html` (the page info widget: info rows, the AI reader row, chip buttons), `render_share_text` (the H1 plus the same rows as markdown, the value of the `Copy share text` button) and `render_head_html` (`rel="alternate"` to `index.md`, `<meta name="description">`, Open Graph `og:title` / `og:description` / `og:type=article` / `og:url`, the page's own URL); the renderer splices them in after the H1. `PageSpec.toc` (subgroup only) is the 文章目录 from `m52_toc.build_toc_links`, and `m66_build_worker.build_one_blog` puts it in place of the README's with `m25_rewrite.replace_subgroup_toc`; the AI reader list comes from `m52_toc.build_toc_articles`, the same selection. So a subgroup's `index.md` can differ from its README in that section, while a blog's `index.md` is still the README minus the local link line. The renderer adds the mermaid.js script only to a page that has a mermaid block.
- `m51_ai_reader.py` builds the chatbot deep links: `AI_READER_BASE_URL` + the prompt, encoded like JS `encodeURIComponent`. The prompt templates are in `constants.py`. A blog prompt names its own `index.md`; a subgroup prompt lists the `index.md` of the posts `m52_toc.select_toc_blogs` picks, the same selection as the 文章目录.
- `m55_search_page.py` writes the private search page, the one page that lists every other page (an invariant with its own tests). Only when `ULBLOG_SEARCH_SLUG` is set: `m67_builder` validates the slug (`m12_ids.is_valid_search_slug`: 20 characters of the `blog_id` charset; `INVALID_SEARCH_SLUG_MESSAGE` otherwise) before anything is written, then after rendering `collect_search_entries` gathers every published page (subgroups and non-draft posts with a VALID `blog_id` and H1; title, description, folder names, source path and URLs only: the body is deliberately left out, measured at about 0.6 MB per 1000 posts without it against about 25 MB with it, which would pass the 5 MB object limit within a few hundred posts) and `write_search_page` writes `<dir_built>/<slug>/index.html`: the index as JSON in a `<script type="application/json">` (every `<` escaped), plus `static/search.css` and `static/search.js` inlined. The search runs in the browser: lowercase substring matching (no Chinese segmentation needed), AND over whitespace terms, a CJK term with no exact hit falls back to "all its character pairs appear"; weights id > title > description > folder names; the table shows the description under each title. UI: `/` focuses the box, a dropdown of the top 8 (↑↓, Enter opens, Cmd/Ctrl+Enter in a new tab), and a type-as-you-search table (source path linking to GitHub via `ULBLOG_GITHUB_REPO_URL` and `m13_urls.github_source_url`, title linking to the page, `blog_id`, each with a copy button). The slug is masked in logs (`m12_ids.mask_search_slug`; a real publish prints the full URL once, at the end); the manifest stores only its SHA-256 (`m12_ids.hash_search_slug`).
- `m56_llms_txt.py` writes the local search index of the `ulblog-search` skill: `write_llms_txt` scans `blogs/` and writes `llms.txt` (one line per subgroup) and `llms-full.txt` (subgroups with their posts indented) into `default_dir_llms_txt(dir_blogs)`, i.e. `<project>/.claude/skills/ulblog-search/`. A line is `- <blog_id> <H1> | <description>` (`|`, because H1s often hold a colon); the URL template is written once in the header. A group has no `blog_id`, so it gets no line; the order is the scan order. Only changed files are written, so a second build reports nothing.
- `m61_build_manifest.py`: a real build writes `manifest_path(dir_built)` = `<dir_built>-manifest.json` (`constants.MANIFEST_SUFFIX`; `tmp/build/blogs-manifest.json`), next to the output, never inside it, holding `domain`, `prefix`, `fingerprint_sources(dir_blogs)` (SHA-256 over path, size and mtime of every `README.md` and copyable asset; `_plan.md` is ignored; only `stat`, no reads), the skipped and draft paths, the search slug's hash, and `objects` (every file the build wrote, with its MD5). `check_build_is_fresh` raises `StaleBuildError` on no manifest, another domain, prefix or search slug, or a changed fingerprint.
- `m41_check.py`: `collect_date_problems(metadata, today=None)` (an error in `check subgroups` / `check blogs`: `updated_at` before `created_at`, or a date in the future), plus `check_groups` / `check_subgroups` / `check_blogs`, which run `collect_doc_problems` and the date rule over a scan result and return one `DocCheck(index, path, problems)` per failing README. `m42_git_freshness.find_stale_updated_at(dir_blogs)` is the warning of `check blogs`: a blog README whose body differs from git `HEAD` while `updated_at` does not; empty outside a git work tree.
- `m14_files.is_copyable_asset` decides which source files are copied next to a page (and fingerprinted); it sits in L1 so both the build worker and the manifest use it.

---

## 6. Pipeline

| Step | Function | Writes |
| :--- | :--- | :--- |
| assign missing IDs | `m63_repair.repair_blog_ids` | subgroup and blog `README.md` (only MISSING `blog_id`; INVALID or duplicate raises before any write; needs no domain or prefix) |
| regenerate 文章目录 | `m64_update_subgroup.update_all_subgroups(domain, prefix)` | subgroup `README.md` |
| check | `m41_check.check_groups` / `check_subgroups` / `check_blogs`, `m42_git_freshness.find_stale_updated_at` (via `ulblog check`) | nothing |
| build | `m67_builder.build_all_blogs(domain, prefix)` | `tmp/build/blogs/<blog_id>/index.html`, `index.md`, assets (cleared first); the local link line of each README; `.claude/skills/ulblog-search/llms.txt` and `llms-full.txt`; `tmp/build/blogs-manifest.json` |
| upload | `m72_publisher.publish_all_blogs(..., dir_blogs=None)` | R2, put only; with `dir_blogs`, refuses a stale build |
| clean up | `m72_publisher.delete_r2_orphans(..., dir_blogs=None)` | R2, delete only; with `dir_blogs`, refuses a stale build, an output changed after the build, a build with skipped pages, or an orphan still named in a non-draft README |

The CLI always passes `dir_blogs` (default `blogs/`) to publish and delete-orphans and exits 2 on a refusal. `ulblog-build-real-run` chains repair → update-subgroup → check-all → build.

Every step takes `real_run=False` by default and returns a report dataclass that the CLI dumps as JSON. Concurrency, and why each kind:

- **Build, processes.** `m67_builder.build_all_blogs` renders with a `ProcessPoolExecutor` (`_render_blogs`): Markdown parsing and Pygments are CPU bound and hold the GIL. Each worker runs `m66_build_worker.build_one_blog` on one page: it renders `index.html`, writes `index.md`, copies its assets, and hashes every file it writes (`m14_files.md5_of_bytes`, the R2 ETag); it returns them in `BuiltBlog.objects`. `PageSpec` is made in the main process so the worker gets a picklable argument. The main process collects the records (`_collect_objects`; the process pool's return values are the channel, so no per-worker files), hashes the files it writes itself (`_write_vendor_files` for `_vendor/` mermaid.js, the search page) with `m14_files.hash_file`, and writes them all into the build manifest as `BuiltObject(key, source, blog_id, md5, size)`, sorted by source path.
- **Publish, threads.** `m72_publisher.publish_all_blogs` (`DEFAULT_PUBLISH_WORKERS` threads): stage 1 runs one `m71_r2.list_remote_etags` (ListObjectsV2) in a thread while `_local_files_from_manifest` takes the MD5s from the manifest without reading any file (the output must hold exactly the listed files, else `StaleBuildError`; with no `dir_blogs` there is no manifest and a thread pool hashes with `_hash_local_file` instead); stage 2, in the main thread only, turns each file into a skip / create / update with `_plan_one_file` (content type from `m71_r2.guess_content_type`); stage 3 runs `_put_one_file` (`m71_r2.put_object_with_md5`, with `IMMUTABLE_CACHE_CONTROL` for the vendor file) in a `ThreadPoolExecutor`, logging `⬆️ [i/n] <key>` in completion order. Then `_log_summary` prints, under a `=` ruler, one block per source README in `blogs/` folder order (`<source>  →  <blog_id>/`, then its created / updated files), the vendor file and the search page last, and the counts; unchanged files are only counted. The search slug is masked everywhere (`m12_ids.mask_search_slug`), in the CLI JSON too, with one exception: a real run ends with `🔎 search page: <full URL>` for the user who runs it (agents only run the dry run).
- **Delete-orphans** is single-threaded: one `list_remote_etags`, then `m71_r2.delete_keys` in `DeleteObjects` batches of 1000. Given a manifest, it runs the same `_local_files_from_manifest` output check as publish before computing orphans.
- Pass `workers=1` in tests and when debugging; `tests/test_m72_publisher.py::TestPublish::test_threaded_and_serial_runs_give_the_same_report` keeps the two modes equal.

---

## 7. How to add a module

1. **Pick the layer** by what the code needs, not by what calls it: pure value helpers are L1, text-level README operations L2, reading `blogs/` L3, check rules L4, a piece of a published page L5, anything that writes `blogs/` or the build output L6, anything that talks to R2 L7. If the code would import a module from its own layer or a higher one, it belongs higher (or the shared part moves down into a lower module).
2. **Pick the number** `mXY`: `X` is the layer, `Y` the next free digit, placed after every module of that layer it imports. Numbers are unique; renumber neighbours only if the order would break the import rule. Never import `config` (pass values in as arguments; only `cli` and `api` read `config`).
3. **Write the module** `cookiecutter_pywf_unlisted_blog_demo/mXY_<name>.py`: the coding line, a docstring whose summary is followed by `Layer: LX <layer name>. I/O: <what it touches>.`, then relative imports (infrastructure first, then numbered modules in ascending order).
4. **Write the test** `tests/test_mXY_<name>.py`: import the subject first, end with the `run_cov_test(...)` block (one argument per line, module `cookiecutter_pywf_unlisted_blog_demo.mXY_<name>`), and cover the module fully (`pywf-oss-write-test`).
5. **Export public names** in `api.py`, one per line, in the block of that module, with the blocks in layer order; add each new name to `tests/test_api.py::test`. Every exported name needs a docstring.
6. **Update this file** (the table in section 3 and the graph in section 4) and the `pypi-cookiecutter_pywf_unlisted_blog_demo` skill for the new public names. Then `mise run cov` (`test_module_layering` must pass), `mise run format`, `mise run lint`.

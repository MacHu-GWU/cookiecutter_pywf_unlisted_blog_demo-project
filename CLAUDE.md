# cookiecutter_pywf_unlisted_blog_demo

<!-- BEGIN project block: facts about THIS library. Edit freely. -->

What this library does: see `README.rst`.

Package: `cookiecutter_pywf_unlisted_blog_demo/` (import name `cookiecutter_pywf_unlisted_blog_demo`).

What the system does and why, and how to use it: the `ulblog-base` skill. How to maintain the code: `maintain-cookiecutter_pywf_unlisted_blog_demo-base` (the module map, the invariants with their code and tests, implementation notes), which loads `ulblog-base` first and never restates it. There is no `pypi-<package_name>` skill: a blog repo made from this template is never installed as a library.

The core rule of this library: a single post opens from its own link, but one link never leads to the others. Changes that add a cross-page link, a root page, a sitemap or RSS feed, a group page, or an enumerable R2 key are design changes: ask first. The one key outside a `<blog_id>/` folder is the shared, versioned `_vendor/mermaid@<version>/mermaid.min.js` (third-party code, nothing about any post); `_vendor/` holds nothing else. The one page that lists every page is the owner's private search page (`search_page.py`), only when `ULBLOG_SEARCH_SLUG` is set, at `<prefix>/<20-character slug>/index.html`; the slug lives in the git-ignored `mise.local.toml`: never print it or write it into a tracked file. Logs mask it as `<search-page>`; only a real `publish` (run by the user) ends with the full URL.

The design, decisions, pipeline, writing standard and CLI reference live in the `ulblog-base` skill (the single source of truth; the Sphinx docs hold only the API reference).

The package is layered: business modules are `mXY_<name>.py` (X = layer, Y = order: L1 primitives … L7 cloud I/O), each importing only lower-numbered modules plus `constants`, `paths`, `logger`; only `cli` and `api` read `config` (`tests/test_api.py::test_module_layering` enforces it). The maintain skill holds the layer map.

README metadata lives in YAML front matter (`blog_id`, `description`, `author`, `created_at`, `updated_at`, and the optional `draft: true` that keeps a post unpublished); the public link is not a field. Every build writes the local link line `🔗 <url> <!-- local-link -->` right below the H1 of each source README (`m65_local_link_sync.sync_local_link`), so a markdown previewer shows the page's link clickable; the build strips it from `index.html` and `index.md`, and nothing reads it back. The build also adds the page info card (主题 / 作者 / dates / link rows, the 📖🤖 AI 伴读 row, buttons including `Copy share text`) and publishes `index.md` next to `index.html`; never write those, or the local link line, by hand. Every build also writes `llms.txt` (subgroups) and `llms-full.txt` (subgroups and posts) into `.claude/skills/ulblog-search/` for the `ulblog-search` skill (`m56_llms_txt.write_llms_txt`); they list every page, so they stay local and are never published or hand-edited.

- The two everyday tasks are `ulblog-build[-real-run]` (repair → update-subgroup → check → build, local) and `ulblog-deploy[-real-run]` (upload to R2); `ulblog-all-real-run` only runs the two real runs in a row; single steps go through the `ulblog` CLI.
- Never run `ulblog-deploy-real-run`, `ulblog-all-real-run` or `ulblog-delete-orphans-real-run` (they touch R2): print the command for the user. `ulblog-build-real-run` and the CLI's local `--real-run` steps (`repair-blog-ids`, `update-subgroup`, `build`) are fine.
- `publish` and `delete-orphans` refuse a stale build (`build_manifest`), and `delete-orphans` refuses to remove a page whose `blog_id` is still in a non-draft README. `repair-blog-ids` never replaces an INVALID `blog_id`. Don't weaken these guards.
- All config (bucket, domain, prefix, R2 credentials) lives in the `[env]` config section of `mise.toml`, read by `config.Config.load()`; secrets come from `home-secret-toml`. There are no `.env` files. Never print the `ULBLOG_R2_ACCESS_KEY`, `ULBLOG_R2_SECRET_KEY` or `ULBLOG_R2_ENDPOINT` values.

<!-- END project block -->

<!-- BEGIN pywf-oss template block: shared by every repo built from the template. Replace as a whole on template upgrade; do not edit per repo. -->

## Conventions

This repo follows the pywf open-source Python library template. **Before creating or restructuring modules, tests, or docs, load the `pywf-oss-base` skill** and read the reference for the job. `<package_name>` below is the import package directory. The rules below are the ones that are easy to break silently. The skill has the reasons and the details.

- Run everything through mise: `mise run inst` (install), `mise run cov` (tests and coverage), `mise run build-doc` (docs). Use `.venv/bin/python`; never `pip install`.
- Python 3.11+ only: `X | None`, `list[str]`; never `T.Optional` / `T.List`. `import typing as T` is the only way typing is imported.
- Every `.py` file starts with `# -*- coding: utf-8 -*-` (on line 2, after a shebang if there is one).
- One imported name per statement: `from abc import e` and `from abc import f` on two lines, never `from abc import e, f`.
- Import order in source files: `typing as T`, then stdlib, then third party, then close-relative libraries, then this package's own modules, always as relative imports, farthest (`...`) before nearest (`.`).
- Public API = `<package_name>/api.py`, one re-exported name per line. Every public name has a docstring, or it is missing from the API docs.
- Test path mirrors source path, with the directory path as a file-name prefix: `<package_name>/a/b/c.py` maps to `tests/a/b/test_a_b_c.py`. Every tested folder has an `all.py` with `is_folder=True`.
- In test files, the subject under test is imported first. The `run_cov_test(...)` block at the bottom puts one argument per line.
- Before finishing a code change: `mise run format`, then `mise run lint`.
- In dataclass / pydantic / SQLAlchemy models, keep one field definition per line, fenced by `# fmt: off` / `# fmt: on`.
- Docs are Sphinx + furo + reST + nbsphinx notebooks. In notebooks, Sphinx roles and directives go in raw cells with `raw_mimetype: text/restructuredtext`. Never edit `docs/source/api/` (generated by docfly).
- Knowledge is written for agents too: what the system does and how to use it goes in `ulblog-base`, how to maintain the code in the `maintain-<package_name>-*` skills, never in a maintainer guide in the docs.
- Never read `$HOME/home_secret.toml`, and never print the values of `GITHUB_TOKEN`, `CODECOV_TOKEN`, `READTHEDOCS_TOKEN`, or `PYPI_TOKEN`.
- `mise run publish`, `mise run release`, `mise run update-github-metadata`, and the `setup-*` tasks change external services: run each one only after the user's yes, one step per yes.
- The changelog is `release-history.rst`. Never edit its `x.y.z (Backlog)` section.

## Skills

| Job | Skill |
| :--- | :--- |
| Set up a new machine or rotate a token | `pywf-oss-setup-machine` |
| Take a new repo live (GitHub, Codecov, Read the Docs) | `pywf-oss-setup-repo` |
| Add a module or subpackage | `pywf-oss-add-module` |
| Write or fix tests | `pywf-oss-write-test` |
| Write a user docs page or notebook | `pywf-oss-write-doc` |
| Update the changelog | `pywf-oss-changelog` |
| Release a version | `pywf-oss-release` |
| Write down how to maintain this repo | `pywf-oss-write-maintain-skill` |
| Fix a red CI run, Codecov upload, or docs build | `pywf-oss-fix-ci` |
| Upgrade or replace dependencies | `pywf-oss-upgrade-deps` |
| Install an optional community skill, or catalog one | `pywf-oss-add-community-skill` |
| Check the repo against the template | `pywf-oss-audit` |
| Write one blog post | `ulblog-write-blog` |
| Plan, write, or revise a series | `ulblog-plan`, `ulblog-write`, `ulblog-revise` |
| Design, pipeline, writing contract, CLI reference | `ulblog-base` |
| Use the `ulblog` CLI and `ulblog-*` tasks | `ulblog-cli` |
| Refresh blog_id, links and 文章目录 | `ulblog-update-index` |
| Build and publish to R2 | `ulblog-cloud-maintain` |
| Make a per-subgroup pointer skill | `ulblog-init-sg` |
| Answer a question from the published posts | `ulblog-search` |
| Not sure which | `pywf-oss-base` |

<!-- END pywf-oss template block -->

## Current Status

Ported from a private production blog system into this seed on 2026-11-29. Open items:

- **Real R2 publish verified on the test bucket.** `index.md` is served as `text/markdown; charset=utf-8` (checked 2026-12-11 with curl).
- **Not yet parameterized.** The seed values to turn into cookiecutter parameters (bucket `ubdemo-seed-bucket`, domain `ubdemo-blogs.example.com`, prefix `ubdemo-prefix/blogs`, default author `UbdemoAuthor`, title `Ubdemo Blog`) are declared nowhere in the tpl repo yet. The CLI name `ulblog` and the task / skill / env prefix `ulblog-` / `ULBLOG_` are **not** parameters: they are the template's fixed interface, the same in every generated repo (decided 2026-12-11). Keep the two apart: never put `ulblog` in a seed value.
- **`updated_at` is maintained by hand.** No tool bumps it; `check blogs` only warns when a body changed against git HEAD while `updated_at` did not.
- **A hand-written AI reader link only fails `check`.** The build still renders such a page (with two AI reader links); only `blog_id` gates the build.
- **No retired blog_id registry.** By decision; see `ulblog-base` `00-design` (the `blog_id` section).
- **Public path equals bucket prefix.** A Cloudflare Transform Rule with a separate public prefix is not supported.
- **Renderer is not CommonMark** (Python-Markdown): nested lists need 4 spaces. markdown-it-py is the candidate if this ever changes; MyST was ruled out.
- **`mise.toml` holds the maintainer's test values right now** (r2.dev domain, prefix `blogs`, real home-secret-toml key paths). Restore the seed values (`ubdemo-blogs.example.com`, `ubdemo-prefix/blogs`, `PLACEHOLDER`) before parameterizing; keep personal values in a git-ignored `mise.local.toml`.
- **`PLACEHOLDER` key paths in `mise.toml`.** The three secret lines read `hst get PLACEHOLDER`; the tpl repo must treat them as parameters, and every user replaces them.

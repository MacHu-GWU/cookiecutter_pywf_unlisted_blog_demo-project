---
description: "The ulblog- mise tasks: the dry-run and -real-run naming rule, which tasks an agent may run, the build composite, the mermaid checker and its node tools, and the stats script. Read before adding or changing a ulblog- task, or before running one."
---

# The `ulblog-` mise Tasks

---

## 1. Naming rule

- A command that changes state has two tasks: the short name is a dry-run (`ulblog-build`), the long name does the work (`ulblog-build-real-run`). The dangerous form is the one that is harder to type.
- Each task passes `--verbose=True --print-json=False`, for people. Scripts call `.venv/bin/ulblog` directly and parse the JSON on stdout.
- Composite tasks chain with `&&`, so a failure stops the chain: `ulblog-check-all`, `ulblog-build` (repair → update-subgroup → build, each as a dry-run, then check-all) and `ulblog-build-real-run` (repair → update-subgroup → check-all → build, all real; check runs before the build so a failing README stops it).
- The other state-changing tasks are single CLI calls: `ulblog-deploy[-real-run]` is `ulblog publish`, `ulblog-delete-orphans[-real-run]` is `ulblog delete-orphans`. They never build: both CLI commands pass `dir_blogs`, so they refuse a stale build (exit 2). Build and deploy stay separate tasks on purpose (the user's decision, 2026-12-11): do not add `depends` between them.
- `ulblog-all-real-run` is only `mise run ulblog-build-real-run && mise run ulblog-deploy-real-run`: a convenience for the user, with no logic of its own and no dry-run twin (a dry-run deploy needs a real build to compare against). It writes to R2, so agents never run it.
- There are no tasks for single local steps. Run them through the CLI: `.venv/bin/ulblog repair-blog-ids [--real-run]`, `mise exec -- .venv/bin/ulblog update-subgroup [--real-run]`, `mise exec -- .venv/bin/ulblog build [--real-run]` (`mise exec --` loads the domain and prefix from the env).

---

## 2. Who may run what

| Tasks | Changes | Agent |
| :--- | :--- | :--- |
| `ulblog-list-*`, `ulblog-stats`, `ulblog-check-*`, `ulblog-build`, `ulblog-deploy`, `ulblog-delete-orphans` (the last two read R2) | nothing | may run |
| `ulblog-build-real-run`, and the CLI `repair-blog-ids --real-run`, `update-subgroup --real-run`, `build --real-run` | local files only | may run, after the user's yes when content files change |
| `ulblog-deploy-real-run`, `ulblog-all-real-run`, `ulblog-delete-orphans-real-run`, and the CLI `publish --real-run`, `delete-orphans --real-run` | the R2 bucket | never; print the command for the user |

- `ulblog repair-blog-ids` needs no domain or prefix; `update-subgroup` and `build` read them from the `mise.toml` env, because links are computed from `blog_id`. `ulblog-build-real-run` changes files under `blogs/` (missing `blog_id`s, README 文章目录, the local link line of every buildable README), not only `tmp/build/blogs/`. It also rewrites `.claude/skills/ulblog-search/llms.txt` and `llms-full.txt` when they change, and writes `tmp/build/blogs-manifest.json`.

---

## 3. Helper scripts

- `.mise/tasks/check_mermaid.py` (`ulblog-check-mermaid`): runs `.mise/mermaid/validate.mjs` with the real mermaid parser under jsdom. It resolves `mise where npm:mermaid` and `npm:jsdom` and sets `NODE_PATH`, so it needs the `node`, `npm:mermaid` and `npm:jsdom` entries in `mise.toml` `[tools]`, but no `node_modules`. `validate.mjs` is a verbatim copy from upstream (its header names the source); fix bugs upstream and copy down. It scans the whole repo, including git-ignored test output.
- `.mise/tasks/ulblog_stats.py` (`ulblog-stats`): counts blogs and subgroups per group through `api.list_blogs`.

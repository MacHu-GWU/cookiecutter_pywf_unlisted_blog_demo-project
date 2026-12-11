---
description: "The ubdemo- mise tasks: the dry-run and -real-run naming rule, which tasks an agent may run, the pipeline composites, the one-time migrate tasks, the mermaid checker and its node tools, and the stats script. Read before adding or changing a ubdemo- task, or before running one."
---

# The `ubdemo-` mise Tasks

---

## 1. Naming rule

- A command that changes state has two tasks: the short name is a dry-run (`ubdemo-build`), the long name does the work (`ubdemo-build-real-run`). The dangerous form is the one that is harder to type.
- Each task passes `--verbose=True --print-json=False`, for people. Scripts call `.venv/bin/ubdemo` directly and parse the JSON on stdout.
- Composite tasks chain with `&&`, so a failure stops the chain: `ubdemo-check-all`, `ubdemo-all[-real-run]`, `ubdemo-deploy-real-run` (which runs repair and update-subgroup twice on purpose).

---

## 2. Who may run what

| Tasks | Changes | Agent |
| :--- | :--- | :--- |
| `ubdemo-list-*`, `ubdemo-stats`, `ubdemo-check-*`, `ubdemo-generate-index`, every dry-run | nothing outside `tmp/` | may run |
| `ubdemo-repair-blog-ids-real-run`, `ubdemo-update-subgroup-real-run`, `ubdemo-build-real-run`, `ubdemo-migrate-metadata-real-run` | local files only | may run, after the user's yes when content files change |
| `ubdemo-publish-real-run`, `ubdemo-all-real-run`, `ubdemo-deploy-real-run`, `ubdemo-delete-orphans-real-run` | the R2 bucket | never; print the command for the user |

- `ubdemo-migrate-metadata[-real-run]` runs `ubdemo migrate-metadata`: a one-time move of the old blockquote metadata into the YAML front matter. It is idempotent and not part of `ubdemo-all` or `ubdemo-deploy-real-run`; run it by hand when old-format READMEs show up (for example after importing posts from the original system).
- `ubdemo-repair-blog-ids` needs no domain or prefix; `ubdemo-update-subgroup`, `ubdemo-build` and `ubdemo-generate-index` read them from the `mise.toml` env, because links are computed from `blog_id`. `ubdemo-build-real-run` also writes the `url` line of every buildable source README (with the current `mise.toml` domain and prefix), so it changes files under `blogs/`, not only `tmp/blogs/`.

---

## 3. Helper scripts

- `.mise/tasks/check_mermaid.py` (`ubdemo-check-mermaid`): runs `.mise/mermaid/validate.mjs` with the real mermaid parser under jsdom. It resolves `mise where npm:mermaid` and `npm:jsdom` and sets `NODE_PATH`, so it needs the `node`, `npm:mermaid` and `npm:jsdom` entries in `mise.toml` `[tools]`, but no `node_modules`. `validate.mjs` is a verbatim copy from upstream (its header names the source); fix bugs upstream and copy down. It scans the whole repo, including git-ignored test output.
- `.mise/tasks/ubdemo_stats.py` (`ubdemo-stats`): counts blogs and subgroups per group through `api.list_blogs`.

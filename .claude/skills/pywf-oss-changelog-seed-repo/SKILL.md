---
name: pywf-oss-changelog-seed-repo
description: "Seed repo only: bump the version this cookiecutter seed repo shares with its template repo (cookiecutter-pywf_unlisted_blog), and write that version's section in release-history-seed-repo.rst, never in release-history.rst. Use in the seed repo instead of pywf-oss-changelog, and before the changelog step of pywf-oss-release, whenever the user wants to update the changelog, record a change, bump the version, or release."
---

This repo is the **seed repo** of the cookiecutter template [cookiecutter-pywf_unlisted_blog](https://github.com/MacHu-GWU/cookiecutter-pywf_unlisted_blog) (the **template repo**). The template repo turns this repo into a template, so a change here is a change to every blog repo generated afterwards. This skill bumps the shared version and writes its section in `release-history-seed-repo.rst`. It is never copied into the template.

Read ../pywf-oss-base/SKILL.md, then:
- ../pywf-oss-base/references/22-versioning-and-changelog.md, for the section format and the categories only

## Current state

- The template repo exists but is still empty (a README only): the seed is not parameterized yet (see "Current Status" in `CLAUDE.md`), and neither repo has a release tag. The seed's `version` is `0.1.1`.
- The template repo's tooling (a `make_template` step, a `sync` that copies the version, an `e2e` check) does not exist yet. The rules below say what it must do once it is written; until then, apply the seed side of each rule and skip the template steps.

## Rules

- **Two changelogs, two jobs.**

  | File | What it is | Edited by a seed release? |
  | :--- | :--- | :--- |
  | `release-history-seed-repo.rst` | This seed repo's own changelog | yes, by this skill |
  | `release-history.rst` | Template content: the starting changelog of every generated blog repo | **never** |

  `pywf-oss-changelog`, and step 2 of `pywf-oss-release`, write to `release-history.rst`. In this repo, use this skill for that step instead. The template repo's version check must refuse a `release-history.rst` that has a section for the current version.

- **One version for two repos.** `version` in this repo's `pyproject.toml` is the version of the template too. The template repo copies it, links every template release to its section here, and must refuse to publish when the two differ. Never bump the version in the template repo.
- **Seed-only files.** `release-history-seed-repo.rst` and this skill (`.claude/skills/pywf-oss-changelog-seed-repo/`) must be in the exclude list of the template repo's make-template step, so they stay out of the template. The `pywf-oss-*` skills, the `ulblog-*` skills and `CLAUDE.md` in the template never mention them.
- **A released version is frozen.** Never reuse a version that has a tag in this repo or in the template repo. Fix a bad release with a new PATCH version.
- **Every template release needs a new seed version.** When a template release changes only the template repo (its parameterization or hooks), still bump the version here, and write a section with one **Miscellaneous** entry: "No changes to the seed; this version changes the template repo only."

## Step 1: Gather state

```bash
git status --short                          # uncommitted work is invisible to git log
git describe --tags --abbrev=0              # last seed tag: the baseline (none yet: use the root commit)
grep '^version' pyproject.toml              # current version
git ls-remote --tags https://github.com/MacHu-GWU/cookiecutter-pywf_unlisted_blog  # template tags
```

Show any uncommitted work, and ask for the user's yes to include it. Without a seed tag, the first section describes everything a generated blog repo gets (as the first section of the `cookiecutter_pywf_open_source_demo` seed did).

## Step 2: Choose the version

Judge from the side of **a person generating a blog repo from the template, and the readers holding links to its published posts**, not from `api.py`: the package is the blog's build tool, not a library anyone installs.

| Level | When | Examples |
| :--- | :--- | :--- |
| MAJOR | Existing template input or existing content breaks: a cookiecutter variable is renamed, removed, or changes meaning; the fixed interface changes (the `ulblog` CLI, the `ulblog-` mise tasks, the `ULBLOG_` env vars); the README front matter contract changes so existing posts stop parsing; or the published layout changes so links readers already hold stop working (the `<prefix>/<blog_id>/` keys, the `blog_id` format) | rename a variable, rename a `ulblog-` task, change the `blog_id` charset or length |
| MINOR | Generated blog repos gain something, compatibly | a new `ulblog` command or mise task, a search page feature, a new skill, a new optional front matter key |
| PATCH | Fixes and small adjustments | fix a doc or a skill, fix a rendering bug, upgrade a dependency, adjust a default |

The new version must be above the current version, the last seed tag, and the last template tag. Propose the level with a one-line reason, then apply it after the user's yes: edit `pyproject.toml`, then `mise run inst`, so the bump changes exactly `pyproject.toml` and `uv.lock`.

## Step 3: Read the changes

```bash
git log <last_tag>..HEAD --oneline
git diff <last_tag>..HEAD --stat
```

Read the diffs of whatever changed: the package, the `ulblog-*` and `pywf-oss-*` skills, mise tasks, CI, docs, dependencies, the sample content in `blogs/`. They are the ground truth.

## Step 4: Write the section

- Insert `VERSION (YYYY-MM-DD)` with today's date directly below the `x.y.z (Backlog)` block, or correct the section if it exists. Never edit the Backlog.
- Follow the format and the category order of `22-versioning-and-changelog.md`.
- Write each entry as what a newly generated blog repo (its author, or its readers) gets or loses, not which seed file changed.
- Keep the heading exactly `VERSION (YYYY-MM-DD)`: the template repo builds its link to this section from that heading, such as `#100-2026-12-13` for `1.0.0 (2026-12-13)`.

Edit the file directly: it is tracked by git.

## Next steps

In this order; each public step needs the user's yes:

1. **This repo:** `mise run cov`, `mise run lint`, and `mise run build-doc` pass.
2. **Template repo** (once its tooling exists): regenerate the template from this working tree, check it, and run a generated blog repo's `cov`, `build-doc` and `ulblog-build` dry-run; the user reviews the artifact diff there.
3. **This repo:** commit and push to `main`, then `mise run release` (the GitHub release and the tag `<version>`, which the template's changelog links to), the same as the release steps of `pywf-oss-release`. `mise run publish` (PyPI) is optional here and only on the user's explicit request: a blog repo never installs this package from PyPI.
4. **Template repo:** its own release, once it has one.

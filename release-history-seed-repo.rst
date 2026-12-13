Seed Repo Release and Version History
==============================================================================
The changelog of this **seed repo** itself. The seed is a runnable project that `cookiecutter-pywf_unlisted_blog <https://github.com/MacHu-GWU/cookiecutter-pywf_unlisted_blog>`_ (the template repo) turns into a cookiecutter template, so every change here is a change to what newly generated blog repos get.

- The seed and the template repo share one version number. The source is ``version`` in this repo's ``pyproject.toml``; the template repo copies it and refuses to publish when the two differ.
- ``release-history.rst`` is template content: the starting changelog of every generated blog repo. It never records the seed's own changes, and is never edited for a seed release.
- This file is excluded from the template. Each template release links to its section here.
- Sections are written by the ``pywf-oss-changelog-seed-repo`` skill.


x.y.z (Backlog)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
**Features and Improvements**

**Minor Improvements**

**Bugfixes**

**Miscellaneous**


1.0.0 (2026-12-13)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
The first stable version. Nothing changes in the blog pipeline, the ``ulblog`` CLI, the ``ulblog-*`` tasks or the published layout since 0.1.1.

**Miscellaneous**

- A generated blog repo's ``README.rst`` no longer shows the Read the Docs, CI, Codecov and PyPI badges or the docs logo, and drops the ``pip install`` section: a blog repo is never installed from PyPI.


0.1.1 (2026-12-13)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
First release recorded in this file. Neither this seed nor the template repo had a release before, so this section describes everything a blog repo generated from this seed gets.

**Features and Improvements**

- Write posts as ``blogs/<group>/<subgroup>/<NN-slug>/README.md``, with YAML front matter (``blog_id``, ``description``, ``author``, ``created_at``, ``updated_at``, and an optional ``draft: true``). A group only organizes; a subgroup is a series whose README ends with its ``## 文章目录``.
- Publish every series and post as an unlisted page on a Cloudflare R2 bucket, under an unguessable 16-character ``blog_id``: one link opens only its own page. There is no home page, archive, sitemap, RSS feed or link between pages.
- Each published page is one self-contained HTML file: code highlighting, an H2 table of contents, mermaid diagrams drawn by one shared, versioned mermaid.js (no third-party CDN), a page info card with copy buttons and share text, an AI reader link, Open Graph tags, ``noindex,nofollow`` and ``no-referrer``. Its markdown source goes up next to it as ``index.md``.
- A series page lists exactly its own published posts, in the same order as its AI reader prompt, regenerated on every build.
- The ``ulblog`` CLI and the ``ulblog-*`` mise tasks: ``ulblog-build[-real-run]`` (fill missing ``blog_id`` values, refresh each 文章目录, check, build, all local), ``ulblog-deploy[-real-run]`` (upload the changed files to R2 concurrently, then print a summary with local paths and URLs), ``ulblog-all-real-run`` (both in a row), ``ulblog-delete-orphans[-real-run]``, and the list, check and stats tasks. A command that changes something is a dry run unless asked for a real run.
- Safety guards: deploy and delete-orphans refuse a build that is stale or was changed after it ran; delete-orphans also refuses after a build that skipped pages, and for a post whose ``blog_id`` still appears in a README that is not a draft; repair never replaces an invalid ``blog_id``.
- ``draft: true`` keeps a post unpublished; on a published post, a rebuild and delete-orphans take it down.
- ``ulblog check`` validates every README field, rejects an ``updated_at`` earlier than ``created_at`` and dates in the future, and warns when a post's body changed since git ``HEAD`` while its ``updated_at`` did not.
- An optional private search page for the owner (``ULBLOG_SEARCH_SLUG``): one page at a secret 20-character path that searches the titles, descriptions, folder names and IDs of every series and post, with series and post filters. A real deploy prints its URL; logs mask it.
- A local ``llms.txt`` / ``llms-full.txt`` index of every page, never published, and the ``/ulblog-search`` skill that answers questions from the published posts.
- Agent skills: ``ulblog-base`` (the design, the pipeline, the writing standard, R2 operations, the CLI reference), with ``ulblog-plan``, ``ulblog-write``, ``ulblog-write-blog``, ``ulblog-revise``, ``ulblog-update-index``, ``ulblog-cloud-maintain``, ``ulblog-init-sg``, ``ulblog-cli`` and ``ulblog-search``; and a maintenance skill for the code.
- All configuration comes from ``[env]`` in ``mise.toml`` plus a git-ignored ``mise.local.toml``; secrets are read through home-secret-toml.

**Miscellaneous**

- The package is a stack of numbered modules in seven layers, from pure primitives to cloud I/O, each importing only lower layers; a test enforces it. Tests cover 100% of the code and use moto, so none touches a real bucket.
- Runtime dependency floors: ``pydantic>=2.13.5``, ``markdown>=3.10.3``, ``pygments>=2.21``, ``pyyaml>=6.0.4``.

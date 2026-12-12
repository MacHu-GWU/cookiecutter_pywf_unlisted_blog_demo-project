---
description: "The invariants that make the blogs unlisted: what is published (index.html, index.md, never _plan.md or drafts), what links a page and its AI reader prompt may contain, the blog_id contract, noindex, the build guards of publish and delete-orphans, and the tests that guard each one. Read before changing the builder, renderer, update_subgroup, publisher or blog_id code, or when an invariant test fails."
---

# Core Invariants

The library exists for one rule: **a single post opens from its own link, but one link never leads to the others.** The design rationale lives in the design reference of the `ulblog-blog-standard` skill (`.claude/skills/ulblog-blog-standard/`); this file lists what the code must keep true.

---

## 1. The invariants and their tests

| Invariant | Enforced in | Test |
| :--- | :--- | :--- |
| The build output root holds only `<blog_id>/` directories, plus `_vendor/` (`VENDOR_DIRNAME`) holding exactly the packaged mermaid.js at `MERMAID_VENDOR_PATH`, written only when a built page has a diagram: no home page, archive, sitemap, RSS or `robots.txt` | `builder.build_all_blogs` writes `dir_built/<blog_id>/`; `builder._write_vendor_files` writes the one vendor file | `tests/test_builder.py::TestUnlistedInvariant::test_top_level_has_only_page_dirs`, `TestDraftsAndBuildTimeToc::test_no_vendor_dir_without_a_diagram` |
| The full index (`llms.txt`, `llms-full.txt`) stays local: it is written into the `ulblog-search` skill folder, never into the build output, so it is never uploaded | `llms_txt.write_llms_txt` writes to `default_dir_llms_txt(dir_blogs)`; `build_all_blogs` takes a separate `dir_llms_txt` | `tests/test_builder.py::TestRealRun::test_real_run_writes_llms_txt_outside_the_build_output` |
| Groups are never built | `builder` builds only subgroups and blogs with a VALID `blog_id` | `test_group_is_never_built` |
| A blog page links to no other page: its header buttons and its AI reader prompt reference only its own `index.html` / `index.md` | `page.render_page_header_html`, `ai_reader.build_blog_prompt(md_url)` with the page's own `md_url`; `renderer` adds no navigation | `test_blog_page_links_only_to_itself` |
| A subgroup page lists exactly its own posts, and its AI reader prompt lists exactly the posts of its 文章目录, in the same order, as `index.md` URLs | `update_subgroup.update_all_subgroups` builds 文章目录 from one subgroup's blogs; `builder._classify_blogs` builds the prompt from `update_subgroup.select_toc_blogs(sg.blogs)` | `test_subgroup_page_links_only_its_own_blogs` |
| The published 文章目录 (in `index.html` and `index.md`) equals the AI reader list, whatever the README holds: both are regenerated at build time from `select_toc_blogs` | `builder._classify_blogs` sets `PageSpec.toc` from `update_subgroup.build_toc_links`; `builder._render_toc` replaces the README's section | `tests/test_builder.py::TestDraftsAndBuildTimeToc::test_published_toc_matches_ai_reader` |
| Drafts are never built, never in a 文章目录, an AI reader prompt or `llms.txt` | `builder._classify_blogs` (to `BuildReport.drafts`), `update_subgroup.select_toc_blogs`, `llms_txt` | `tests/test_builder.py::TestDraftsAndBuildTimeToc::test_draft_is_not_built`, `test_draft_not_in_llms_txt_and_manifest_written` |
| Each page dir has `index.md`, its README minus the local link line (no published file carries that line), and it is the only `.md` published; `_plan.md` and any other `.md` never leave the machine | `builder.build_one_blog` writes `RAW_MD_FILENAME` and copies only `is_copyable_asset` files; `publisher._iter_local_files` allows `.md` only by the exact name `RAW_MD_FILENAME` (`.md` is not in `ALLOWED_PUBLIC_FILE_EXTS`) | `test_raw_md_is_source_and_plan_md_stays_local`, `test_local_link_line_is_not_published`, `tests/test_publisher.py::test_publish_uploads_index_md_only` |
| A body with a hand-written AI reader link (`AI_READER_BASE_URL`) is INVALID: the build adds the link, a source copy would duplicate and go stale | `parser._build_body` | `tests/test_parser.py::test_ai_reader_link_in_body_is_invalid` and the subgroup / group variants |
| The build manifest lives next to the output root (`<dir_built>-manifest.json`), never inside it, so it is never uploaded | `build_manifest.manifest_path` | `tests/test_build_manifest.py::test_manifest_path_is_next_to_the_output`, `test_top_level_has_only_page_dirs` |
| publish and delete-orphans refuse a stale build (no manifest, another domain or prefix, sources changed); delete-orphans also refuses after a build that skipped pages, or for an orphan whose `blog_id` is still in a non-draft README | `build_manifest.check_build_is_fresh`, `publisher._delete_r2_orphans_impl` (`UnsafeDeleteError`), when `dir_blogs` is given (the CLI always gives it) | `tests/test_publisher.py::TestBuildGuards`, `tests/test_build_manifest.py::TestCheckBuildIsFresh` |
| Every page has `noindex,nofollow` and `no-referrer` | `renderer.ROBOTS_META_CONTENT`, `renderer.REFERRER_META_CONTENT` | `test_every_page_is_noindex`, `tests/test_renderer.py::test_render_noindex_and_no_referrer` |
| Every R2 key is `<prefix>/<blog_id>/<file>`, with no sequence number, slug or group name; the one exception is `<prefix>/` + `MERMAID_VENDOR_PATH` (`_vendor/mermaid@<version>/mermaid.min.js`), byte-identical to the packaged file, uploaded with an immutable `Cache-Control`. `_vendor` can never be a `blog_id` (`_` is not in the charset) | `publisher._build_s3_key`, `publisher._iter_local_files` (two levels, plus the vendor file by exact path) | `tests/test_publisher.py::TestPublishedKeysAreUnguessable`, `test_page_dir_names_are_unguessable`, `tests/test_constants.py::test_mermaid_pins_agree` |
| The private search page is the one page that links to every other page. It exists only when `ULBLOG_SEARCH_SLUG` is set, at `<prefix>/<slug>/index.html` with a 32-character slug of the `blog_id` charset (about 187 bits, never a valid `blog_id`); the slug lives only in the git-ignored `mise.local.toml`, is validated before any write, and is never logged; the page has `noindex,nofollow` and `no-referrer` and loads nothing external | `search_page.write_search_page`, `builder._build_all_blogs_impl` | `tests/test_search_page.py`, `tests/test_builder.py::TestDraftsAndBuildTimeToc::test_search_page`, `test_bad_search_slug_fails_before_any_write` |
| A slug changed in the config makes the build stale (the manifest stores only the slug's SHA-256); after a rebuild the old search page is an ordinary orphan, so rotating the slug retires a leaked URL | `build_manifest.check_build_is_fresh(search_slug=...)`, `publisher` | `tests/test_publisher.py::TestBuildGuards::test_rotating_the_search_slug_retires_the_old_page`, `tests/test_build_manifest.py::TestCheckBuildIsFresh::test_search_slug_must_match_without_being_stored` |
| Nothing under `<prefix>/_vendor/` is ever an orphan: an older mermaid version stays for readers holding an old page | `publisher._delete_r2_orphans_impl` filters the `_vendor/` prefix | `tests/test_publisher.py::TestBuildGuards::test_vendor_folder_is_shared_and_never_an_orphan` |
| A `blog_id` is never replaced: repair fills only MISSING ones and refuses an INVALID one before writing anything | `repair.repair_blog_ids` raises `InvalidBlogIdError` (CLI exit 2) | `tests/test_repair.py::TestGenerateId::test_invalid_id_is_refused` |

- The search page is a deliberate, owner-only exception decided by the user on 2026-12-11 (they chose publishing with a secret slug over a local-only page, knowing a leaked URL exposes the whole collection until the slug is rotated). It does not open the door to other listing pages: any further page that links to more than its own posts is still a design change.
- A change that adds any of these is a design change, not a feature: a breadcrumb, "next post" or "back to series" link, a root `index.html`, a sitemap, an RSS feed, a group page, a key that contains a folder name. Stop and ask the user.
- The only reference a page makes outside its own directory is `../_vendor/mermaid@<version>/mermaid.min.js`, and only on a page with a diagram (`test_blog_page_links_only_to_itself` allows exactly that path). `_vendor/` holds third-party code that knows nothing about any post, so guessing its URL leads to no page. Putting anything there that depends on the posts (a list, a shared asset of one series, a generated file) is a design change: ask first.
- Hand-written links between posts in a post's body are allowed: the writing standard only advises against them. The tests above build posts without such links, so they check that the *system* adds none. Do not turn the advice into a check. (The hand-written AI reader link is different: it is a generated element, so the parser rejects it.)
- `index.md` publishes the front matter too (`description`, `author`, dates). That is by design; never put anything there that must stay private.
- An AI reader prompt is a URL fragment on a third-party page (`mini-tools.easyscalecloud.com`); the fragment never reaches that server and the page sends `no-referrer`. A prompt must never name a URL other than the page's own `index.md`, or for a subgroup, its own posts'. Adding any other URL to a prompt template in `constants.py` is a design change.

---

## 2. The `blog_id` contract

- 16 characters from `constants.BLOG_ID_CHARSET` (57 characters: base62 minus `0`, `1`, `l`, `o`, `O`), about 93 bits, generated by `utils.new_blog_id` with `secrets.choice`.
- Assigned once by `repair.repair_blog_ids` or `init.init_*`, then never changed: `repair` fills only MISSING ids, leaves every VALID `blog_id` untouched, and raises `repair.InvalidBlogIdError` on an INVALID one (almost always a typo of a published id: replacing it would move the post to a new URL and let `delete-orphans` break the old one; the author restores it by hand) and `repair.DuplicateBlogIdError` on duplicates, both before any write. `builder.build_all_blogs` raises `ValueError` on duplicates too.
- Taking a post down is `draft: true`, a rebuild, then `delete-orphans`; removing the `blog_id` from a README that is not a draft does not work, because the guard searches the raw README text.
- A retired `blog_id` must never be reused. There is no registry of retired IDs (the original design called for one); the entropy makes a collision impractical. If a registry is ever added, `repair` must check it.
- Subgroups have a `blog_id` in the same front matter field as blogs, and share the same namespace.

---

## 3. Accepted leaks

- An image URL contains its post's `blog_id`, so a leaked image leads back to its post (one directory per page keeps relative image paths working).
- A leaked subgroup link exposes that whole series, by design.
- `*-viz.html` companion pages are hand-written and copied as they are; the renderer's noindex does not apply to them. The sample `blogs/.../demo-viz.html` sets its own meta tags.

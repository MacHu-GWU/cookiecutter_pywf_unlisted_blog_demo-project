---
description: "How m54_renderer.py turns a README.md into a self-contained HTML page: Python-Markdown with two custom preprocessors, Pygments, client-side mermaid from the vendored `_vendor/` copy, the H2-only table of contents, the generated page header injected after the H1, inlined static files, and why MyST was not used. Read before changing how a page renders, adding a markdown feature, or swapping the markdown engine."
---

# Renderer

---

## 1. Pipeline

`m54_renderer.render_markdown_to_html(content, title=None, header_html="", head_html="")`:

1. `m21_frontmatter.strip_frontmatter` removes the leading `---` block (found by `find_frontmatter_close`, the same finder the parser uses). The front matter never reaches the HTML directly; its values come back through `header_html`.
2. `_insert_toc_marker` puts `[TOC]` after the H1, or after a blockquote that directly follows the H1 (a leftover of the old metadata blockquote, which no longer exists; a post that opens with a quote gets the TOC below it).
3. Python-Markdown runs with `tables`, `toc` (`toc_depth "2-2"`: H2 only, title `目录`, `slugify_unicode`), and two preprocessors:
   - `_MermaidPreprocessor` (priority 27) stashes ```` ```mermaid ```` blocks as escaped `<pre class="mermaid">`.
   - `_FencedCodePreprocessor` (priority 26, before the built-in `fenced_code` at 25) highlights other fenced blocks with Pygments (`linenos="table"`, class `codehilite`) under a header bar with the language and a Copy button.
4. `header_html` is spliced in right after the first `</h1>` of the converted body (at the top if there is no H1). The TOC therefore sits below the header.
5. The page shell inlines `static/blog.css`, the Pygments `default` style and `static/copy.js`, appends `head_html` inside `<head>` (description, Open Graph tags, the `index.md` alternate link, from `m53_page.render_head_html`), loads mermaid only when the body has a `<pre class="mermaid">` (it is about 3.5 MB), as a classic `<script src="../_vendor/mermaid@<version>/mermaid.min.js">` (`_MERMAID_SRC`, relative to the page, so a domain change needs no rebuild of that tag and a local preview of `tmp/build/blogs/` works) followed by `mermaid.initialize({ startOnLoad: true })`, and adds the robots and referrer meta tags (`constants.ROBOTS_META_CONTENT`, `REFERRER_META_CONTENT`; `02-core-invariants.md`). With no H1 and no `title`, the page title is `constants.DEFAULT_SITE_TITLE`.

---

## 2. The generated page header

`m66_build_worker.build_one_blog` passes `m53_page.render_page_header_html(spec)` as `header_html` and `m53_page.render_head_html(spec)` as `head_html`. `m53_page.make_page_spec` (called by `m67_builder._classify_blogs`) fills the `PageSpec` in the main process (it is picklable for the worker pool), including `title` from the H1; a front matter field (or H1) that is not VALID becomes `""` and its row is left out.

- `<header class="ub-page-header">` is one card, the page info widget. First a `<ul class="ub-info">` of rows, each `<span class="ub-key">` + `<span class="ub-val">`: 主题 (description), 作者, 发布于, 更新于 (the `PAGE_INFO_LABEL_*` constants; empty values are skipped), the page link (本文链接, or 本系列链接 on a subgroup page), and last the `<li class="ub-ai-reader">` row (badge `AI_READER_BADGE`, label `AI_READER_BLOG_LABEL` or `AI_READER_SUBGROUP_LABEL`, link `AI_READER_LINK_TEXT` opening `spec.ai_reader_url` with `rel="noopener noreferrer"`). Then the chip bar: `ID <blog_id>`, `Copy link`, `Copy raw link`, `Copy share text` as `ub-copy` buttons with `data-copy` (handled by `static/copy.js`), and `raw ↗`, a relative link to `index.md`.
- `Copy share text` carries `render_share_text(spec)`: `# <title>`, a blank line, then `- <label>: <value>` for the text rows and the page link; no AI reader row (by the user's choice: the recipient finds it on the page). The info rows and the share text come from the same `_text_rows`, so they cannot drift. It names only the page itself; `test_share_text_names_only_its_own_page` guards that.
- Button labels are English; the row labels and AI reader text follow the content language and live in `constants.py`.
- `<head>`: `<link rel="alternate" type="text/markdown" href="index.md">` and `<meta name="description">`.
- Styles for `ub-*` classes are in `static/blog.css`. None of this is ever written back to a README; the parser rejects a hand-written AI reader link.

The output is one self-contained file. Images are not rewritten: relative paths work because `m66_build_worker.build_one_blog` copies assets next to `index.html`.

---

## 3. Known limitations

- Python-Markdown is not CommonMark: a nested list item needs 4 spaces of indentation. The writing standard says so (the writing-style reference, `07-writing-style`, of the `ulblog-base` skill).
- The fenced-code regexes match only blocks that start at column 0.
- mermaid is vendored, not loaded from a CDN: `static/mermaid.min.js` (the npm package's `dist/mermaid.min.js`, MIT, license in `static/mermaid.LICENSE`) at exactly `constants.MERMAID_VERSION`. The `@{ shape: ... }` node syntax needs 11.3 or later. The build copies it to `tmp/build/blogs/` + `MERMAID_VENDOR_PATH` when any page has a diagram (`m67_builder._write_vendor_files`); every page shares that one file, so the browser downloads it once.
- To upgrade mermaid: replace `static/mermaid.min.js` and `static/mermaid.LICENSE` from the new npm release, bump `MERMAID_VERSION` and the `npm:mermaid` pin in `mise.toml` together (`tests/test_constants.py::test_mermaid_pins_agree` fails otherwise), run `mise run ulblog-check-mermaid`, rebuild and deploy. The new version gets a new path; the old file stays on R2 (never an orphan), so nothing a reader already holds breaks.

---

## 4. Why not MyST

Decided with the user when this repo was created. MyST's strength is cross-document structure (toctree, `{ref}`, directives), which is exactly what this library must not produce; a Sphinx build also emits genindex, search and prev/next navigation that would each need suppressing and testing. Rendering single pages through myst-docutils gives docutils-style HTML and would need a custom writer to reach the current layout. If the engine is ever replaced for CommonMark compliance, the candidate is markdown-it-py, keeping the two preprocessor behaviors and the invariant tests.

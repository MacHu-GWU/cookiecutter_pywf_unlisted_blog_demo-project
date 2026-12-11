---
description: "How renderer.py turns a README.md into a self-contained HTML page: Python-Markdown with two custom preprocessors, Pygments, client-side mermaid, the H2-only table of contents, inlined static files, and why MyST was not used. Read before changing how a page renders, adding a markdown feature, or swapping the markdown engine."
---

# Renderer

---

## 1. Pipeline

`renderer.render_markdown_to_html(content, title=None)`:

1. `strip_frontmatter` removes the leading `---` block.
2. `_insert_toc_marker` puts `[TOC]` after the H1 and its metadata blockquote, so the table of contents sits below the metadata.
3. Python-Markdown runs with `tables`, `toc` (`toc_depth "2-2"`: H2 only, title `目录`, `slugify_unicode`), and two preprocessors:
   - `_MermaidPreprocessor` (priority 27) stashes ```` ```mermaid ```` blocks as escaped `<pre class="mermaid">`.
   - `_FencedCodePreprocessor` (priority 26, before the built-in `fenced_code` at 25) highlights other fenced blocks with Pygments (`linenos="table"`, class `codehilite`) under a header bar with the language and a Copy button.
4. The page shell inlines `static/blog.css`, the Pygments `default` style and `static/copy.js`, loads mermaid 11 from `_MERMAID_CDN`, and adds the robots and referrer meta tags (`02-core-invariants.md`).

The output is one self-contained file. Images are not rewritten: relative paths work because `builder` copies assets next to `index.html`.

---

## 2. Known limitations

- Python-Markdown is not CommonMark: a nested list item needs 4 spaces of indentation. The user docs say so (`docs/source/02-Writing-A-Blog/index.rst`).
- The fenced-code regexes match only blocks that start at column 0.
- mermaid is pinned to major version 11 on the CDN; the `@{ shape: ... }` node syntax needs 11.3 or later. Before a major bump, validate every mermaid block in `blogs/` with `mise run ubdemo-check-mermaid` against the new version.

---

## 3. Why not MyST

Decided with the user when this repo was created. MyST's strength is cross-document structure (toctree, `{ref}`, directives), which is exactly what this library must not produce; a Sphinx build also emits genindex, search and prev/next navigation that would each need suppressing and testing. Rendering single pages through myst-docutils gives docutils-style HTML and would need a custom writer to reach the current layout. If the engine is ever replaced for CommonMark compliance, the candidate is markdown-it-py, keeping the two preprocessor behaviors and the invariant tests.

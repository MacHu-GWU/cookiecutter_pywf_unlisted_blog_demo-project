.. _writing-a-blog:

Writing a Blog
==============================================================================
Each level of the content tree has one ``README.md`` with a fixed shape. ``mise run ubdemo-check-all`` checks it, and ``ubdemo log <path>`` shows which field is missing or invalid.


Folder Names
------------------------------------------------------------------------------
- Group and subgroup folders: letters, digits and ``-`` only, for example ``sample-group``.
- Blog folders: the same characters, starting with a number that sets the order, for example ``01-markdown-rendering-showcase``. The rest is an English slug of the H1.
- Folder names never reach the published URL, so you can rename or move a folder at any time. The ``blog_id`` stays the same.


A Blog ``README.md``
------------------------------------------------------------------------------
.. code-block:: markdown

    ---
    blog_id: KiD5drreWe3gqKtd
    ---

    # 示例文章一: Markdown 渲染特性一览

    > - **主题**: 一两句话说明这篇文章讲什么.
    > - **作者**: UbdemoAuthor
    > - **更新时间**: 2026-11-29
    > - **本文链接**: [https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/KiD5drreWe3gqKtd/index.html](https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/KiD5drreWe3gqKtd/index.html)

    正文.

    ## 1. 第一节

- **YAML front matter** holds only ``blog_id``. Leave it empty in a new file; ``mise run ubdemo-repair-blog-ids-real-run`` fills it in. Once a ``blog_id`` is set, never change it: readers may hold the old link.
- **The metadata blockquote** sits right after the H1. ``本文链接`` is generated from the ``blog_id``; do not edit it by hand.
- **Headings:** exactly one H1; H2 numbered as ``## 1. Title``, with a ``---`` line between H2 sections; H3 for subsections; no H4 or deeper. The page's table of contents lists the H2 headings only.


A Subgroup ``README.md``
------------------------------------------------------------------------------
.. code-block:: markdown

    ---
    blog_id: FuGJGUQsbWRiHawb
    ---

    # 示例主题一

    > - **主题**: 这个系列讲什么.
    > - **更新时间**: 2026-11-29
    > - **本文链接**: [https://...](https://...)

    系列介绍.

    ## 文章目录

    - [示例文章一: Markdown 渲染特性一览](https://.../KiD5drreWe3gqKtd/index.html)

``## 文章目录`` is always the last section. ``mise run ubdemo-update-subgroup-real-run`` rewrites it from the posts in the subgroup, in folder order; never edit it by hand. A post that fails its checks is left out.


A Group ``README.md``
------------------------------------------------------------------------------
Just an H1 and free text. No front matter. It is never built, and it should not list its subgroups.


Rendering Features
------------------------------------------------------------------------------
The renderer (:mod:`cookiecutter_pywf_unlisted_blog_demo.renderer`) is a thin layer on Python-Markdown. Everything it supports is used in the sample post ``blogs/sample-group/sample-subgroup/01-markdown-rendering-showcase/README.md``:

- Paragraphs, **bold**, *italic*, ``inline code``, links, hard line breaks (two trailing spaces).
- Bullet and numbered lists. A nested item is indented by **4 spaces**: Python-Markdown does not follow CommonMark here, and 2 spaces render as a flat list.
- Blockquotes, including nested ones.
- Tables.
- Fenced code blocks. With a language tag they are highlighted by Pygments, with line numbers, a language label and a Copy button. Without a tag they render as plain text.
- ``mermaid`` blocks, kept as source and drawn in the browser by mermaid.js 11 from a CDN. Run ``mise run ubdemo-check-mermaid`` to validate them; a label with brackets or parentheses must be quoted.
- Images, referenced by a relative path to a file next to ``README.md``, for example ``![图](architecture.svg)``. Use ``.png``, ``.jpg``, ``.jpeg``, ``.webp`` or ``.svg``, already compressed; the build copies them as they are.
- Hand-written companion pages named ``*-viz.html``, copied next to the post. Keep them self-contained, and link only back to ``index.html``.

Every page gets ``<meta name="robots" content="noindex,nofollow">`` and ``<meta name="referrer" content="no-referrer">``.


Links Between Posts
------------------------------------------------------------------------------
The system never adds a link from one post to another: a post page links only to itself, and a subgroup page lists only its own posts. As a rule, do not hand-write links to other posts either, because each one lets a reader walk from one link to the next. It is a guideline, not a check: an occasional link to a related post is fine when it helps the reader.

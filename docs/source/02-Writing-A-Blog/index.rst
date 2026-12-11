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
    description: "一两句话说明这篇文章讲什么."
    author: "UbdemoAuthor"
    created_at: "2026-11-29"
    updated_at: "2026-11-29"
    ---

    # 示例文章一: Markdown 渲染特性一览

    正文.

    ## 1. 第一节

Everything structured lives in the **YAML front matter**; the markdown after it is only what you write.

.. list-table::
    :header-rows: 1
    :widths: 18 52 30

    * - Field
      - What it holds
      - Who writes it
    * - ``blog_id``
      - 16-character random ID, the page's address. Bare value. Never changed once set: readers may hold the link.
      - ``ubdemo init`` or ``mise run ubdemo-repair-blog-ids-real-run``
    * - ``url``
      - The page's own public link, so you see it when you open the file locally. Bare value, right below ``blog_id``.
      - the build only; never by hand
    * - ``description``
      - One or two sentences on what the post covers. Shown under the title and used as the page's link preview text.
      - you; ``init`` writes it empty and ``check`` reports it until filled
    * - ``author``
      - The author's name, shown in the page's info card. Blogs only.
      - ``init`` (``--author``)
    * - ``created_at``
      - ``"YYYY-MM-DD"``, the day the post was created. Never changes.
      - ``init``
    * - ``updated_at``
      - ``"YYYY-MM-DD"``, the last day the body changed. A typo fix may leave it alone.
      - you

- Keep the order above; the tools write the fields in this order. Quote text and dates with double quotes.
- **The** ``url`` **line is written by the build.** The link is ``https://<domain>/<prefix>/<blog_id>/index.html``. Every build writes it right below ``blog_id``, refreshed from the current domain and prefix, so it never goes stale. It is there for you, when you open the README in an editor or a file search; the build itself always derives the link from ``blog_id``. A post not built yet has no ``url``, and that is fine; ``ubdemo build-blog-url <blog_id>`` prints the link meanwhile.
- **Headings:** exactly one H1, right after the front matter; H2 numbered as ``## 1. Title``, with a ``---`` line between H2 sections; H3 for subsections; no H4 or deeper. The page's table of contents lists the H2 headings only.


A Subgroup ``README.md``
------------------------------------------------------------------------------
.. code-block:: markdown

    ---
    blog_id: FuGJGUQsbWRiHawb
    description: "这个系列讲什么."
    created_at: "2026-11-29"
    updated_at: "2026-11-29"
    ---

    # 示例主题一

    系列介绍.

    ## 文章目录

    - [示例文章一: Markdown 渲染特性一览](https://.../KiD5drreWe3gqKtd/index.html)

The same fields as a blog, without ``author``. ``## 文章目录`` is always the last section. ``mise run ubdemo-update-subgroup-real-run`` rewrites it from the posts in the subgroup, in folder order, deriving each link from the post's ``blog_id``; never edit it by hand. A post without a valid ``blog_id`` or H1 is left out.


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


What the Build Adds to Every Page
------------------------------------------------------------------------------
Never write these in ``README.md``; the build generates them from the front matter on every page, right under the H1:

- **One info card** listing 主题 (the description), 作者, 发布于, 更新于, the page's own link (本文链接, or 本系列链接 on a subgroup page), and, as its last, highlighted row, the 📖🤖 AI 伴读 link. A row whose front matter field is empty or invalid is left out.
- **Buttons** at the bottom of the card: ``ID <blog_id>``, ``Copy link`` (the page), ``Copy raw link`` (its markdown), ``Copy share text``, and ``raw ↗``. ``Copy share text`` copies the H1 and the card's rows (without the AI 伴读 row) as markdown, ready to paste into a chat:

  .. code-block:: markdown

      # 示例文章一: Markdown 渲染特性一览

      - 主题: 用一篇短文覆盖渲染器支持的所有 Markdown 特性, ...
      - 作者: UbdemoAuthor
      - 发布于: 2026-11-29
      - 更新于: 2026-11-29
      - 本文链接: https://<domain>/<prefix>/<blog_id>/index.html

- **About the AI 伴读 link.** It opens a page that hands a ready-made prompt to Claude, ChatGPT, Gemini or another chatbot. On a blog page the prompt asks the chatbot to read that post's raw markdown and guide the reader through it; on a subgroup page it lists the raw markdown of every post in the series (the same posts as ``文章目录``) and asks for a guided tour of the whole series. ``check`` reports a hand-written AI reader link in the body as an error.

Next to each ``index.html`` the build also publishes ``index.md``, a byte-for-byte copy of ``README.md``. Chatbots and agents read it instead of the HTML. Nothing else ending in ``.md`` is ever published, so planning notes such as ``_plan.md`` stay on your machine.


Moving From the Old Format
------------------------------------------------------------------------------
Earlier versions kept the metadata in a blockquote under the H1 (``> - **主题**: ...``, ``> - **作者**: ...``, ``> - **更新时间**: ...``, ``> - **本文链接**: ...``). Convert such files once:

.. code-block:: console

    $ mise run ubdemo-migrate-metadata              # list the files still in the old format
    $ mise run ubdemo-migrate-metadata-real-run     # convert them

主题 becomes ``description``, 作者 becomes ``author``, 更新时间 fills both ``created_at`` and ``updated_at``, and 本文链接 is dropped. A subgroup's old hand-written AI reading line above ``## 文章目录`` is dropped too. Files already in the new format are left alone, so running it twice is safe.


Links Between Posts
------------------------------------------------------------------------------
The system never adds a link from one post to another: a post page links only to itself, and a subgroup page lists only its own posts. As a rule, do not hand-write links to other posts either, because each one lets a reader walk from one link to the next. It is a guideline, not a check: an occasional link to a related post is fine when it helps the reader.

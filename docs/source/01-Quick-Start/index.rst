.. _quick-start:

Quick Start
==============================================================================
This project publishes a set of markdown blogs as static HTML pages to a public Cloudflare R2 bucket. Anyone with the link to one post can open it without logging in, but one link never leads to the other posts. See :ref:`design` for why it works this way.

All commands run through `mise <https://mise.jdx.dev/>`_. Every command that changes a file or the bucket has two forms: the short name is a dry-run that only reports what would happen, and the ``-real-run`` name does the work.


Install
------------------------------------------------------------------------------
.. code-block:: console

    $ mise run inst

This creates ``.venv/`` and installs the ``ulblog`` command line tool into ``.venv/bin/``.


The Content Tree
------------------------------------------------------------------------------
Posts live under ``blogs/`` in three levels:

.. code-block:: text

    blogs/
    └── <group>/                    # local organization only, never published
        ├── README.md
        └── <subgroup>/             # a series: published as one table-of-contents page
            ├── README.md
            └── <NN-slug>/          # one post: published as one page
                ├── README.md
                └── cover.svg       # images sit next to README.md

- A **group** is a folder for you. It has no ``blog_id``, is never built, and does not list its subgroups.
- A **subgroup** is a series. It has its own ``blog_id`` and becomes the only shareable collection page: it lists the posts of this subgroup and nothing else.
- A **blog** is one post. It has its own ``blog_id`` and becomes one page.

The repository ships one example: ``blogs/sample-group/sample-subgroup/01-markdown-rendering-showcase/``. It uses every rendering feature, so building it is the quickest way to see what a page looks like.


Your First Post
------------------------------------------------------------------------------
Create the folders and their ``README.md`` files with the CLI. The subgroup and blog commands assign a fresh ``blog_id`` and write the front matter, dated today:

.. code-block:: console

    $ .venv/bin/ulblog init group blogs/my-group
    $ .venv/bin/ulblog init subgroup blogs/my-group/my-series --description="这个系列讲什么."
    $ .venv/bin/ulblog init blog blogs/my-group/my-series/01-my-first-post --author="Your Name" --description="这篇讲什么."

Edit the H1 and write the body (see :ref:`writing-a-blog`), then bring the local files up to date and check them:

.. code-block:: console

    $ mise run ulblog-repair-blog-ids-real-run      # assign a blog_id where it is missing
    $ mise run ulblog-update-subgroup-real-run      # regenerate each subgroup's 文章目录
    $ mise run ulblog-check-all                     # group, subgroup and blog README.md
    $ mise run ulblog-check-mermaid                 # mermaid syntax, without a browser


Build and Preview
------------------------------------------------------------------------------
.. code-block:: console

    $ mise run ulblog-build-real-run

The build clears ``tmp/blogs/`` and writes one ``tmp/blogs/<blog_id>/`` per subgroup and per blog: ``index.html``, ``index.md`` (a copy of the source) and the post's images. ``tmp/blogs/`` is a local mirror of the bucket prefix. Open any ``index.html`` in a browser to check it. Publishing is covered in :ref:`publishing-to-r2`.


Useful Read-Only Commands
------------------------------------------------------------------------------
.. list-table::
    :header-rows: 1

    * - Command
      - What it prints
    * - ``mise run ulblog-list-blogs``
      - every group, subgroup and blog
    * - ``mise run ulblog-stats``
      - blog and subgroup counts per group
    * - ``.venv/bin/ulblog log <path>``
      - the parse status of every field of one ``README.md``, as JSON
    * - ``.venv/bin/ulblog new-blog-id``
      - a fresh random ``blog_id``
    * - ``mise run ulblog-generate-index``
      - a markdown index of every post to ``tmp/blog-index.md`` (local only, never published)

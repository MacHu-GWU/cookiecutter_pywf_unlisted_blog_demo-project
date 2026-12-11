.. _publishing-to-r2:

Publishing to R2
==============================================================================
Publishing copies ``tmp/blogs/`` to a public Cloudflare R2 bucket. Read :ref:`design` first if you want to know why R2.


One-Time Setup
------------------------------------------------------------------------------
1. **Create a bucket** in the Cloudflare dashboard, then make it public under the bucket's **Settings**:

   - **Public Development URL** (``r2.dev``): enable it to get ``pub-<hash>.r2.dev``. Quick for testing, but rate-limited and not meant for production.
   - **Custom Domains**: connect a domain whose DNS zone is in the same Cloudflare account. Use this for real readers: it gets Cloudflare's cache and security settings.

   Either way, a public R2 bucket serves objects by exact key only: it cannot be listed.

2. **Create an R2 API token** (R2 → Manage API tokens) with **Object Read & Write** on this bucket only. Note its Access Key ID, its Secret Access Key, and the S3 endpoint ``https://<account_id>.r2.cloudflarestorage.com``. Store the three values in ``$HOME/home_secret.toml``.

3. **Fill in the config section of** ``mise.toml``. All configuration lives in ``[env]``, read by :meth:`Config.load() <cookiecutter_pywf_unlisted_blog_demo.config.Config.load>`; there are no ``.env`` files. Non-secret values are written in place; each secret is read with the home-secret-toml CLI, so replace ``PLACEHOLDER`` with that secret's key path:

   .. code-block:: toml

       UBDEMO_R2_BUCKET_NAME = "ubdemo-seed-bucket"
       UBDEMO_R2_DOMAIN_NAME = "ubdemo-blogs.example.com"   # the r2.dev host or your custom domain
       UBDEMO_R2_PREFIX_NAME = "ubdemo-prefix/blogs"
       UBDEMO_R2_ACCESS_KEY = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"
       UBDEMO_R2_SECRET_KEY = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"
       UBDEMO_R2_ENDPOINT = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"

   Every object goes under ``<prefix>/<blog_id>/`` in the bucket, and every public URL is ``https://<domain>/<prefix>/<blog_id>/index.html``. Changing the domain or prefix later is safe: no README stores a public link except the generated ``文章目录``, so run ``mise run ubdemo-update-subgroup-real-run``, then rebuild and publish.

   The variables exist only inside mise, so run commands as ``mise run <task>`` or ``mise exec -- .venv/bin/ubdemo ...``. A command that needs a value that is not set stops and names the missing variable. The ``domain``, ``prefix`` and ``bucket`` can also be overridden per command with ``--domain``, ``--prefix`` and ``--bucket``; the credentials cannot, so they never appear on a command line.

4. **The prefix is both the key prefix and the URL path.** ``UBDEMO_R2_PREFIX_NAME`` is used for the bucket keys and for the public links alike, so the public path is exactly the bucket prefix. Choose a prefix you are happy to show in readers' links. Serving a different public path (for example ``/blogs/`` for a bucket prefix ``public-blogs/``) would need a Cloudflare Transform Rule plus a separate URL prefix setting, which this project does not have.


The Pipeline
------------------------------------------------------------------------------
.. list-table::
    :header-rows: 1

    * - Step
      - Dry-run
      - Real run
      - What it changes
    * - Assign missing ``blog_id``
      - ``ubdemo-repair-blog-ids``
      - ``ubdemo-repair-blog-ids-real-run``
      - local ``README.md`` files
    * - Regenerate ``文章目录``
      - ``ubdemo-update-subgroup``
      - ``ubdemo-update-subgroup-real-run``
      - local subgroup ``README.md`` files
    * - Build HTML
      - ``ubdemo-build``
      - ``ubdemo-build-real-run``
      - ``tmp/blogs/``
    * - Upload
      - ``ubdemo-publish``
      - ``ubdemo-publish-real-run``
      - the bucket: uploads only, never deletes
    * - All of the above, in order
      - ``ubdemo-all``
      - ``ubdemo-all-real-run``
      - all of the above
    * - Remove orphans
      - ``ubdemo-delete-orphans``
      - ``ubdemo-delete-orphans-real-run``
      - the bucket: **deletes** objects

Each task name is ``mise run <name>``. The dry-run of ``publish`` and ``delete-orphans`` still reads the bucket to compare, so it needs the credentials too.

A typical release of new posts:

.. code-block:: console

    $ mise run ubdemo-repair-blog-ids-real-run
    $ mise run ubdemo-update-subgroup-real-run
    $ git add blogs && git commit -m "Add new posts"
    $ mise run ubdemo-all            # read the report
    $ mise run ubdemo-all-real-run


How Upload Works
------------------------------------------------------------------------------
``publish`` uses boto3 ``put_object`` against the R2 S3 endpoint, not ``aws s3 sync``:

- It compares each local file's MD5 with the remote ETag and uploads only what changed. ``aws s3 sync`` compares size and time, and every build rewrites ``index.html``, so it would upload everything every time.
- ``put_object`` is always a single-part upload, so the ETag is the MD5 of the body. Files over 5 MB are refused, because a multipart upload would break that comparison.
- It sends ``Content-MD5``, so R2 rejects a body corrupted in transit, and sets ``Content-Type`` from an explicit extension map.
- Only ``<blog_id>/<file>`` with an allowed extension (``.html``, ``.png``, ``.jpg``, ``.jpeg``, ``.webp``, ``.svg``, ``.py``) is uploaded. Stray files such as ``.DS_Store`` never reach the bucket.


Removing Orphans
------------------------------------------------------------------------------
When you delete a post or replace an image, the old objects stay in the bucket. ``delete-orphans`` lists every object under the prefix that has no counterpart in ``tmp/blogs/`` and, in the real run, deletes them in batches of 1000.

Always run ``mise run ubdemo-build-real-run`` first. If ``tmp/blogs/`` holds no ``index.html`` at all, the command refuses to continue, because every remote object would look like an orphan. A deleted post's link stops working for every reader who has it, and its ``blog_id`` must never be given to another post.


Output for Scripts and Agents
------------------------------------------------------------------------------
Every batch command takes two independent switches: ``--verbose`` prints progress to stderr, and ``--print-json`` (the default) prints the result as JSON to stdout. The mise tasks use ``--verbose=True --print-json=False`` for people; a script can use ``--print-json`` and parse stdout.

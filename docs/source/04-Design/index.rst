.. _design:

Design
==============================================================================
This page explains why the publishing system looks the way it does, which simpler options were ruled out, and what it does and does not protect against. Read it to decide whether the model fits your content.


The Goal
------------------------------------------------------------------------------
One sentence: **a single post is easy to share, but the whole collection is hard to discover.**

- *Easy to share* means a reader with the link opens a formatted page. No login, no sign-up, no access step.
- *Hard to discover* means that holding one link gives no way to find the others. The site must not look like a traditional blog: no home page, no archive, no RSS feed, no structure that can be enumerated.

This is obscurity, not security, and the design says so. Call it **weakly public**. Any public URL will, given time, be crawled, indexed or posted somewhere; one post leaking at a time is accepted. What the design prevents is someone systematically taking the whole collection in one go.

Readers sometimes want to read a series in order, so the content is organized as group / subgroup / blog, and only the subgroup level offers a shareable table-of-contents page. Sharing a subgroup link shares that series, and nothing beyond it.


Options That Were Ruled Out
------------------------------------------------------------------------------
- **A public wiki space or a public Git repository.** The entry point is a directory tree: from any page, one step up shows everything. It also hands control back to a vendor that can change its public-link rules overnight.
- **PDF.** The easiest form to forward, re-upload and bundle. A web page has more friction to copy, especially on a phone, and that friction is wanted.
- **A traditional static blog site.** As soon as there is a home page or an archive, the tree is back. Even an empty home page invites scripts to probe the structure.


Cloudflare R2 with Unguessable Keys
------------------------------------------------------------------------------
The storage needs four properties: public URLs without authentication; objects fetched by exact key with no way to list them; near-zero cost for a long tail of rarely read pages; and a standard, portable protocol.

Cloudflare R2 fits. It speaks the S3 protocol, has zero egress fees, and — the deciding point — **a public R2 bucket does not allow listing its contents** (`Cloudflare docs <https://developers.cloudflare.com/r2/buckets/public-buckets/>`_). Anonymous visitors can only ``GET`` an exact key; listing needs API credentials on the authenticated endpoint. Without that, no naming scheme would help, because one list call would return every key. On AWS S3 the same result needs a bucket policy that grants ``s3:GetObject`` but not ``s3:ListBucket``, plus Block Public Access and ACL settings, each a chance to get it wrong.


URL and Layout
------------------------------------------------------------------------------
Locally, ``blogs/`` keeps meaningful structure for the author. Remotely, all of it is dropped: a prefix per topic would leak how many posts each topic has and shrink the space to search. Each page gets one flat directory named by its ``blog_id``:

.. code-block:: text

    <bucket>/<prefix>/<blog_id>/index.html
    <bucket>/<prefix>/<blog_id>/architecture.svg

    https://<domain>/<prefix>/<blog_id>/index.html

**One directory per page** keeps image references natural: ``![](architecture.svg)`` next to ``README.md`` becomes ``<img src="architecture.svg">`` next to ``index.html``, so nothing is rewritten and local preview matches production. Deleting a post's directory removes its images too. The cost: an image URL contains the ``blog_id``, so a leaked image leads back to its post. That is accepted, since one post leaking is already accepted.

**Group pages are never built**, and nothing at the root of the prefix is published: no ``index.html``, no sitemap, no RSS, no ``robots.txt``. Every page carries ``noindex,nofollow`` and ``no-referrer``. The test suite checks all of this on every run (``TestUnlistedInvariant`` in ``tests/test_builder.py`` and ``TestPublishedKeysAreUnguessable`` in ``tests/test_publisher.py``).


Raw Markdown and the AI Reader
------------------------------------------------------------------------------
Each page directory also holds ``index.md``, a copy of the source ``README.md`` minus its local link line, and each page carries an "AI 伴读" link. Neither widens what a link reveals:

- ``index.md`` sits under the same unguessable ``blog_id`` as ``index.html`` and holds the same text. A blog's markdown links to no other post; a subgroup's lists exactly the posts its page already lists.
- The AI reader link carries its prompt in the URL fragment, which browsers never send to a server, and the page sends no ``Referer``. A blog's prompt names only that post's ``index.md``; a subgroup's names only the posts of that series.
- Only the file named ``index.md`` is published. Any other ``.md`` next to a post, such as a ``_plan.md`` planning note, stays local.

Prompts point at the markdown, not the HTML: a chatbot reads plain text more reliably and more cheaply. The tests check all three points on every run.

**The local link line.** Each source ``README.md`` carries its own public link right below the H1, ``🔗 <https://...> <!-- local-link -->``, so the page's address shows, clickable, when the file is opened in a markdown previewer or found by a desktop file search; no separate index or search app is needed. It sits in the body because previewers show front matter values as plain text. A stored copy can go stale, so no person writes it: every build rewrites it from ``blog_id`` and the current domain and prefix, and nothing reads it back. It is local only: the build strips it before rendering ``index.html`` and writing ``index.md``.


The ``blog_id``
------------------------------------------------------------------------------
A ``blog_id`` is the permanent identity of a post or a subgroup. It is decoupled from the title, the path and the content: renaming, moving or rewriting a post never changes it. Once assigned it never changes, and a retired ``blog_id`` is never given to another post, because readers may still hold the old link and would silently get different content.

**Why not a 10-digit number.** About 9 × 10\ :sup:`9` values, roughly 2\ :sup:`33`. At R2's price of about $0.36 per million reads, scanning the whole space costs a few thousand dollars, well within reach of a competitor who wants the whole collection.

**Why not a UUID.** 122 bits is plenty, but 36 characters make an ugly link.

**The choice: 16 characters from a 57-character alphabet**, in the style of a video ID. Start from base62 (``0-9A-Za-z``) and drop the characters that are easy to confuse: ``0`` and ``1`` among digits, ``l`` and ``o`` among lowercase letters, ``O`` among uppercase. That leaves 8 + 24 + 25 = 57 characters, and 16 × log\ :sub:`2`\ (57) ≈ 93 bits, far beyond brute force. Two bits are given up so that a reader who reads a link aloud or copies it by hand does not mix up characters.

IDs are generated with :mod:`secrets`, never by hand: ``mise run ulblog-repair-blog-ids-real-run`` fills in every missing or invalid ``blog_id``, leaves every valid one untouched, and refuses to run if two files share a ``blog_id``. There is no registry of retired IDs; with 93 bits of entropy a collision with a retired ID is not a practical risk.


Images
------------------------------------------------------------------------------
Images are files: they go in the post's folder and are copied to its ``<blog_id>/`` directory with their names unchanged. The build does not compress, convert or resize them; compress them before adding them. Re-encoding an already optimized image often makes it larger, and responsive variants save next to nothing for a reader who opens one post once.


Where the Index Lives
------------------------------------------------------------------------------
The author needs a full index: how many posts, which series, what is published. That index must never be in the bucket, because it is exactly the systematic entry point the design avoids. It stays local: ``README.md`` files in the repository, and the ``llms.txt`` and ``llms-full.txt`` that every build writes into the ``ulblog-search`` skill folder (``.claude/skills/ulblog-search/``), so an agent can search the posts without the bucket ever holding a list of them. If one reader needs a curated bundle, make a subgroup for it: its page has its own unguessable ``blog_id`` and lists only the chosen posts.


Terms
------------------------------------------------------------------------------
**Strongly public**
    URLs can be enumerated; exposing one exposes all. A public repository, a public wiki space, a traditional blog.

**Weakly public**
    URLs cannot be enumerated; one post can be shared, the collection is hard to find. The goal of this design.

**Orphan object**
    An object in the bucket that no local post produces any more: a deleted post's directory, or an image that was replaced. Clean it up deliberately with ``delete-orphans``, never automatically.

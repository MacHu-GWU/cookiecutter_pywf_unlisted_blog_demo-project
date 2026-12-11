# -*- coding: utf-8 -*-

"""
Module-level constants. For the design, see ``docs/source/04-Design/index.rst``.
"""

import enum

# 57-character charset: base62 minus the visually ambiguous characters.
#   Digits:    drop 0 (looks like O/o), drop 1 (looks like l), keep 2-9: 8 chars
#   Lowercase: drop l (looks like 1), drop o (looks like 0), keep the other 24
#   Uppercase: drop O (looks like 0),                        keep the other 25
BLOG_ID_CHARSET = "23456789abcdefghijkmnpqrstuvwxyzABCDEFGHIJKLMNPQRSTUVWXYZ"
BLOG_ID_LENGTH = 16

# Extensions allowed to be uploaded publicly to R2. A strict allowlist: any file
# not listed here is never uploaded (this blocks ``.DS_Store`` / ``Thumbs.db`` /
# temp files / stray clutter).
# Current choices:
#   - ``.html`` is the output rendered by the builder.
#   - ``.png/.jpg/.webp/.svg`` are image assets.
#   - ``.py`` is reserved for downloadable code samples.
# To allow more later (e.g. ``.gif``, ``.pdf``), change only this constant.
ALLOWED_PUBLIC_FILE_EXTS = frozenset(
    {".html", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".py"}
)

# The subset of the set above that the builder copies from the blog source
# directory to the output directory. ``.html`` is excluded because HTML follows
# its own naming convention, see :data:`PUBLIC_HTML_SUFFIX`.
COPYABLE_SOURCE_EXTS = ALLOWED_PUBLIC_FILE_EXTS - frozenset({".html"})

# File name suffix that marks a hand-written HTML side page.
#
# Some blogs need a few standalone static pages (visualizations, interactive
# self-tests, large roadmaps) that markdown cannot express, so they are written
# by hand as HTML in the blog source directory and published along with it.
#
# **Why a naming convention instead of simply allowing ``.html``:** ``.html`` is
# the extension most likely to pile up as junk in a working directory (pages
# saved from a browser, local preview output, editor caches). Accepting only this
# suffix turns "publish this side page" into an explicit declaration by the
# author; any HTML that slips in by accident stays local.
#
# A side benefit: the body the builder renders is named ``index.html``, which can
# never match this suffix, so a side page in the source directory can never
# overwrite the body.
PUBLIC_HTML_SUFFIX = "-viz.html"

# Fixed H2 heading of the child blog link list on an index page. This heading is
# always the last section of the index page, so code can locate the child link
# section by matching it.
INDEX_PAGE_TOC_HEADING = "文章目录"


# Opening and closing delimiter of the YAML frontmatter.
FRONTMATTER_DELIMITER = "---"

# Format of a blockquote property line: `> - **{key}**: {value}`.
QUOTE_FIELD_FORMAT = "> - **{key}**: {value}"

# Markdown link format: `[{title}]({url})`.
LINK_FORMAT = "[{title}]({url})"

# TOC entry format: `- [{title}]({url})`.
TOC_ENTRY_FORMAT = "- [{title}]({url})"


class MetadataKeyEnum(enum.Enum):
    blog_id = "blog_id"


class PropertyKeyEnum(enum.Enum):
    topic = "主题"
    author = "作者"
    update_at = "更新时间"
    link = "本文链接"


class EnvVarNameEnum(str, enum.Enum):
    """
    Environment variable names read by
    :class:`~cookiecutter_pywf_unlisted_blog_demo.config.Config`.

    Member names match the ``Config`` field names one to one. Values come from
    the ``[env]`` table of ``mise.toml``: non-sensitive ones are written there
    directly, sensitive ones are read through home-secret-toml.
    """

    # fmt: off
    r2_bucket_name = "UBDEMO_R2_BUCKET_NAME"  #: R2 bucket name.
    r2_domain_name = "UBDEMO_R2_DOMAIN_NAME"  #: Public domain, used to build each post's link.
    r2_prefix_name = "UBDEMO_R2_PREFIX_NAME"  #: Key prefix inside the bucket, also the path prefix of public URLs.
    r2_access_key = "UBDEMO_R2_ACCESS_KEY"  #: Access Key ID of the R2 API token. Sensitive.
    r2_secret_key = "UBDEMO_R2_SECRET_KEY"  #: Secret Access Key of the R2 API token. Sensitive.
    r2_endpoint = "UBDEMO_R2_ENDPOINT"  #: ``https://<account_id>.r2.cloudflarestorage.com``. Contains the account ID, so treat as sensitive.
    # fmt: on

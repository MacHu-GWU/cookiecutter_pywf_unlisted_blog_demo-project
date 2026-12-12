# -*- coding: utf-8 -*-

"""
Module-level constants. For the design, see the ``ulblog-base`` skill
(``.claude/skills/ulblog-base/references/00-design.md``).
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


#: Opening and closing delimiter of the YAML front matter.
FRONTMATTER_DELIMITER = "---"

#: The local link line, ``🔗 <url> <!-- local-link -->``, sits right below the
#: H1 of a source README, written by the build and never published (see
#: :mod:`.m22_local_link`). The marker comment identifies the line.
LOCAL_LINK_PREFIX = "🔗 "
LOCAL_LINK_MARKER = "<!-- local-link -->"

#: TOC entry format: ``- [{title}]({url})``.
TOC_ENTRY_FORMAT = "- [{title}]({url})"

#: File name of the source document in every group, subgroup and blog folder.
README_FILENAME = "README.md"

#: File name of the rendered page in each ``<blog_id>/`` directory.
INDEX_HTML_FILENAME = "index.html"

#: File name of the raw markdown source published next to ``index.html``. It is
#: a verbatim copy of the source ``README.md``, for AI readers and the
#: ``raw`` button. Only this one ``.md`` name is ever published: ``.md`` is not
#: in :data:`ALLOWED_PUBLIC_FILE_EXTS`, so planning notes such as ``_plan.md``
#: next to a post never leave the machine.
RAW_MD_FILENAME = "index.md"

#: The one top-level folder next to the ``<blog_id>/`` page folders, in the
#: build output and under the R2 prefix. It holds third-party files shared by
#: every page (today only mermaid.js), never anything about a post, so knowing
#: its name leads to no page. ``delete-orphans`` never deletes under it.
VENDOR_DIRNAME = "_vendor"

#: The mermaid version shipped in ``static/mermaid.min.js`` (MIT, license in
#: ``static/mermaid.LICENSE``). It is part of the published path, so the file
#: under one path never changes and can be cached forever; an upgrade gets a
#: new path. See the renderer for the upgrade checklist.
MERMAID_VERSION = "11.16.1"

#: Path of the vendored mermaid.js, relative to the build root and to the R2
#: prefix. Pages with a diagram load it as ``../`` + this path.
MERMAID_VENDOR_PATH = f"{VENDOR_DIRNAME}/mermaid@{MERMAID_VERSION}/mermaid.min.js"


class MetadataKeyEnum(str, enum.Enum):
    """
    Keys of the YAML front matter, in the order the emitter writes them.

    Subgroups and blogs share all keys except ``author`` and ``draft``, which
    only blogs have. Groups have no front matter.
    """

    # fmt: off
    blog_id = "blog_id"  #: Permanent random ID, the page's directory name on R2. Bare value.
    description = "description"  #: One or two sentences on what the document covers.
    author = "author"  #: Blog only.
    created_at = "created_at"  #: ``YYYY-MM-DD``, the day the document was created.
    updated_at = "updated_at"  #: ``YYYY-MM-DD``, the last day the body changed.
    draft = "draft"  #: Blog only, optional. ``true`` keeps the post unpublished; written only when true.
    # fmt: on


# ============================================================================
# AI reader links
# ============================================================================
# Each published page gets an "AI reader" link below its H1, added at build
# time and never written in the source. The link opens a fallback page that
# carries a prompt in its URL fragment: the reader copies it with one click and
# continues in Claude, ChatGPT, Gemini or another chatbot. The fragment never
# reaches the fallback page's server.

#: Fallback page prefix, everything up to and including ``#q=``. Same encoding
#: as ``esc_mini_tools_chatbot_deeplink.build_deeplink``.
AI_READER_BASE_URL = (
    "https://mini-tools.easyscalecloud.com/tools/chatbot-deeplink-fallback#q="
)

#: Row labels of the page info widget, in display order. The same labels start
#: the lines of the share text.
PAGE_INFO_LABEL_DESCRIPTION = "主题"
PAGE_INFO_LABEL_AUTHOR = "作者"
PAGE_INFO_LABEL_CREATED_AT = "发布于"
PAGE_INFO_LABEL_UPDATED_AT = "更新于"
#: Link row label on a blog page.
PAGE_INFO_LABEL_BLOG_LINK = "本文链接"
#: Link row label on a subgroup page.
PAGE_INFO_LABEL_SUBGROUP_LINK = "本系列链接"

#: Badge text shown before the link: an open book and a robot.
AI_READER_BADGE = "📖🤖 AI 伴读"

#: Label and link text on a blog page.
AI_READER_BLOG_LABEL = "用 AI 读这篇文章, 或者边读边问:"
#: Label and link text on a subgroup page.
AI_READER_SUBGROUP_LABEL = "让 AI 带你读完这个系列:"
#: Link text on both page kinds.
AI_READER_LINK_TEXT = "在 Claude, ChatGPT 或 Gemini 中打开 ↗"

#: Prompt of a blog page. ``{md_url}`` is the post's ``index.md``.
AI_READER_BLOG_PROMPT_TEMPLATE = """请先完整读取这篇文章的 Markdown 原文: {md_url}
(不要凭印象作答; 打不开就直接告诉我, 别猜.)

然后带我读:

1. 先给一段导读: 这篇要解决什么问题, 核心观点是什么, 文章是怎么展开的.
2. 指出值得深究的地方, 再给我 3 到 5 个值得追问的问题.

之后我会追问, 回答时:

- 引用原文时保留原文措辞, 不要转述完再当引用.
- 原文里没有的, 明确标注这是你的推断.
- 默认简洁, 我说 "展开" 再详细.
- 用我提问的语言回答."""

#: Prompt of a subgroup page. ``{articles}`` is a ``- [title](md_url)`` list,
#: entry for entry the same posts as the subgroup's 文章目录.
AI_READER_SUBGROUP_PROMPT_TEMPLATE = """先逐篇完整读取以下文章的 Markdown 原文 (不要凭印象作答; 打不开的直接告诉我, 别猜):

{articles}

然后带我读, 目标是让我读得更轻松:

1. 全局导览: 每篇的核心论点一句话, 以及几篇之间的关系 (互补 / 冲突 / 递进).
2. 按主题而不是按文章顺序拆解要点, 区分哪些是事实数据, 哪些是作者立场.
3. 主动补位: 指出值得深究之处, 作者含糊或有争议之处, 再给我 3 到 5 个我可能想不到但值得问的问题.

之后我会追问, 回答时:

- 引用用 [title](url) 加原文关键短语定位, 保留原文措辞, 不要转述完再当引用.
- 原文里没有的, 明确标注这是你的推断.
- 默认简洁, 我说 "展开" 再详细.
- 用我提问的语言回答."""


class EnvVarNameEnum(str, enum.Enum):
    """
    Environment variable names read by
    :class:`~cookiecutter_pywf_unlisted_blog_demo.config.Config`.

    Member names match the ``Config`` field names one to one. Values come from
    the ``[env]`` table of ``mise.toml``: non-sensitive ones are written there
    directly, sensitive ones are read through home-secret-toml.
    """

    # fmt: off
    r2_bucket_name = "ULBLOG_R2_BUCKET_NAME"  #: R2 bucket name.
    r2_domain_name = "ULBLOG_R2_DOMAIN_NAME"  #: Public domain, used to build each post's link.
    r2_prefix_name = "ULBLOG_R2_PREFIX_NAME"  #: Key prefix inside the bucket, also the path prefix of public URLs.
    r2_access_key = "ULBLOG_R2_ACCESS_KEY"  #: Access Key ID of the R2 API token. Sensitive.
    r2_secret_key = "ULBLOG_R2_SECRET_KEY"  #: Secret Access Key of the R2 API token. Sensitive.
    r2_endpoint = "ULBLOG_R2_ENDPOINT"  #: ``https://<account_id>.r2.cloudflarestorage.com``. Contains the account ID, so treat as sensitive.
    search_slug = "ULBLOG_SEARCH_SLUG"  #: Optional. 20-character slug of the private search page; empty means no search page. Secret: keep it in ``mise.local.toml``.
    github_repo_url = "ULBLOG_GITHUB_REPO_URL"  #: Optional. ``https://github.com/<owner>/<repo>``, for the source links on the search page.
    # fmt: on


# ============================================================================
# Seed values: the demo's defaults, to become cookiecutter parameters
# ============================================================================

#: The ``<title>`` of a page that has no H1.
DEFAULT_SITE_TITLE = "Ubdemo Blog"

#: The default ``author`` of ``ulblog init blog``.
DEFAULT_AUTHOR = "UbdemoAuthor"


# ============================================================================
# Page <head> policy
# ============================================================================

#: The robots directive in every page's ``<head>``. Pages are shared through
#: unguessable URLs, so they must not be indexed by search engines, and
#: crawlers must not follow the links on them.
ROBOTS_META_CONTENT = "noindex,nofollow"

#: The referrer policy in every page's ``<head>``. Readers click external
#: links in the text (and the AI reader link); ``no-referrer`` keeps the page
#: URL (which contains the blog_id) out of third-party logs via the
#: ``Referer`` header.
REFERRER_META_CONTENT = "no-referrer"


# ============================================================================
# The private search page
# ============================================================================

#: Length of the search page slug: about 117 bits with the 57-character
#: ``blog_id`` charset, stronger than any one ``blog_id`` (16, about 93 bits),
#: and a different length, so a slug can never pass as a ``blog_id``.
SEARCH_SLUG_LENGTH = 20

#: Page kind of a post in the search index.
SEARCH_KIND_BLOG = "blog"

#: Page kind of a subgroup in the search index.
SEARCH_KIND_SUBGROUP = "subgroup"


# ============================================================================
# Local-only index files and the build manifest
# ============================================================================

#: File name of the subgroup-only index.
LLMS_TXT_FILENAME = "llms.txt"

#: File name of the full index (subgroups and posts).
LLMS_FULL_TXT_FILENAME = "llms-full.txt"

#: Name of the skill folder the build writes both files into.
LLMS_TXT_SKILL_NAME = "ulblog-search"

#: Suffix added to the output folder name to get the manifest file name.
MANIFEST_SUFFIX = "-manifest.json"

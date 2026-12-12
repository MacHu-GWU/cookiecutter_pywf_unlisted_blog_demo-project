# -*- coding: utf-8 -*-

"""
AI reader deep links and prompts.

Layer: L5 page artifacts. I/O: none (pure).

The "AI reader" chatbot deep links shown below the H1 of every published page.

The link opens a fallback page whose URL fragment carries a prompt: the reader
copies it with one click and continues in Claude, ChatGPT, Gemini or another
chatbot. The fragment never reaches any server, and the page itself sends no
``Referer`` (``no-referrer``), so the fallback page learns nothing.

- A **blog** page's prompt names one URL: the post's raw markdown,
  ``<prefix>/<blog_id>/index.md``.
- A **subgroup** page's prompt lists the raw markdown of every post in the
  series, the same posts as its 文章目录, so the chatbot can guide the reader
  through the whole series.

Prompts point at ``index.md``, never at the HTML page: the markdown is the
plain source, cheaper and more reliable for a chatbot to read.

The encoding is the one of ``esc_mini_tools_chatbot_deeplink.build_deeplink``
(JavaScript ``encodeURIComponent``), reimplemented here so there is no extra
dependency. :mod:`.m67_builder` adds the links at build time; source files never
contain them, and the parser marks a body that does as INVALID.
"""

from __future__ import annotations

from urllib.parse import quote

from .constants import AI_READER_BASE_URL
from .constants import AI_READER_BLOG_PROMPT_TEMPLATE
from .constants import AI_READER_SUBGROUP_PROMPT_TEMPLATE
from .constants import TOC_ENTRY_FORMAT
from .m11_models import Link


#: Characters ``encodeURIComponent`` leaves alone besides letters, digits, ``-_.``.
_SAFE = "!~*'()"


def build_deeplink(prompt: str) -> str:
    """
    The deep link URL of a prompt, byte for byte the URL that
    ``esc_mini_tools_chatbot_deeplink.build_deeplink`` returns for it.
    """
    return AI_READER_BASE_URL + quote(prompt, safe=_SAFE, encoding="utf-8")


def build_blog_prompt(md_url: str) -> str:
    """The prompt of a blog page: read this one post, then guide me."""
    return AI_READER_BLOG_PROMPT_TEMPLATE.format(md_url=md_url)


def build_subgroup_prompt(articles: list[Link]) -> str:
    """
    The prompt of a subgroup page.

    :param articles: one :class:`~.m11_models.Link` per post, in series order;
        each ``url`` is the post's ``index.md``.
    """
    lines = "\n".join(
        TOC_ENTRY_FORMAT.format(title=a.title, url=a.url) for a in articles
    )
    return AI_READER_SUBGROUP_PROMPT_TEMPLATE.format(articles=lines)


def build_blog_ai_reader_url(md_url: str) -> str:
    """The AI reader deep link of a blog page."""
    return build_deeplink(build_blog_prompt(md_url))


def build_subgroup_ai_reader_url(articles: list[Link]) -> str:
    """The AI reader deep link of a subgroup page."""
    return build_deeplink(build_subgroup_prompt(articles))

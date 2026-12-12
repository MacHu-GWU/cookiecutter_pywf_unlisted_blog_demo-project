# -*- coding: utf-8 -*-

"""
The private full-text search page: one self-contained HTML file that lists
and searches every published page, for the owner only.

**This is the one deliberate exception to the core rule.** Every other page
leads to no other page; this one leads to all of them. It is protected only by
its URL: ``https://<domain>/<prefix>/<search_slug>/index.html``, where the slug
is 20 characters of the ``blog_id`` charset (about 117 bits), set in
``ULBLOG_SEARCH_SLUG`` (keep it in the git-ignored ``mise.local.toml``) and
never written anywhere in the repo. Without a slug the build writes no search
page. If the URL leaks, put a new slug in the config, rebuild, deploy, and run
``delete-orphans``: the old page is an orphan and goes away.

The page holds, for every page the build publishes (non-draft posts and
subgroups with a VALID ``blog_id`` and H1): kind, ``blog_id``, title, public
URL, source path, GitHub URL of the source (when ``ULBLOG_GITHUB_REPO_URL`` is
set), the folder names, description and the body as plain text. The search
runs in the browser over that embedded JSON: plain substring matching, so
Chinese needs no word segmentation; a CJK term with no exact hit falls back to
matching all its character pairs. See ``static/search.js``.
"""

from __future__ import annotations

import dataclasses
import html as _html
import importlib.resources
import json
import re
from pathlib import Path

from .constants import BLOG_ID_CHARSET
from .constants import INDEX_HTML_FILENAME
from .local_link import strip_local_link
from .renderer import REFERRER_META_CONTENT
from .renderer import ROBOTS_META_CONTENT
from .renderer import strip_frontmatter
from .scanner import list_blogs
from .utils import build_blog_url

#: Length of the search page slug: about 117 bits with the 57-character
#: ``blog_id`` charset, stronger than any one ``blog_id`` (16, about 93 bits),
#: and a different length, so a slug can never pass as a ``blog_id``.
SEARCH_SLUG_LENGTH = 20

#: Page kinds in the search index.
SEARCH_KIND_BLOG = "blog"
SEARCH_KIND_SUBGROUP = "subgroup"

_STATIC_PKG = importlib.resources.files(__package__).joinpath("static")

_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_FENCE_RE = re.compile(r"^\s{0,3}(```|~~~).*$", re.M)
_LINE_MARK_RE = re.compile(r"^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+", re.M)
# Emphasis and code marks; ``_`` is kept, so ``snake_case`` stays searchable.
_INLINE_MARK_RE = re.compile(r"[*`~]+")


def is_valid_search_slug(slug: str) -> bool:
    """Exactly :data:`SEARCH_SLUG_LENGTH` characters of the ``blog_id`` charset."""
    return len(slug) == SEARCH_SLUG_LENGTH and all(c in BLOG_ID_CHARSET for c in slug)


@dataclasses.dataclass(frozen=True)
class SearchEntry:
    """One page in the search index."""

    # fmt: off
    kind: str  #: :data:`SEARCH_KIND_BLOG` or :data:`SEARCH_KIND_SUBGROUP`.
    blog_id: str  #: The page's ``blog_id``.
    title: str  #: The H1.
    url: str  #: Public URL of the page's ``index.html``.
    source_path: str  #: Path of the source README, relative to the repo root.
    github_url: str  #: The source on GitHub, or ``""`` without a repo URL.
    folders: str  #: Folder names from group down, joined by ``" / "``.
    description: str  #: The description, or ``""``.
    body: str  #: The body as plain text (markdown marks removed).
    # fmt: on


def markdown_to_search_text(content: str) -> str:
    """
    The body of a README as plain text for searching: no front matter, no
    local link line, no images, link text kept, markdown marks and HTML tags
    removed (``_`` kept, for identifiers), whitespace collapsed. Code inside
    fences is kept; the fence lines are not.
    """
    text = strip_local_link(strip_frontmatter(content))
    text = _IMAGE_RE.sub(" ", text)
    text = _LINK_RE.sub(r"\1", text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _FENCE_RE.sub(" ", text)
    text = _LINE_MARK_RE.sub(" ", text)
    text = _INLINE_MARK_RE.sub("", text)
    return " ".join(text.split())


def _github_url(github_repo_url: str, source_path: str) -> str:
    if not github_repo_url:
        return ""
    return f"{github_repo_url.rstrip('/')}/blob/HEAD/{source_path}"


def collect_search_entries(
    dir_blogs: Path,
    domain: str,
    prefix: str,
    github_repo_url: str = "",
) -> list[SearchEntry]:
    """
    Every page the build publishes, in scan order (group, subgroup, then its
    posts): subgroups and non-draft posts with a VALID ``blog_id`` and H1.

    :param github_repo_url: e.g. ``https://github.com/<owner>/<repo>``; the
        source link is ``<url>/blob/HEAD/<path>``. Empty means no link.
    """
    dir_root = dir_blogs.parent
    entries: list[SearchEntry] = []
    scan_result = list_blogs(dir_blogs=dir_blogs, valid_only=False)
    for g in scan_result.groups:
        for sg in g.subgroups:
            pages = [(SEARCH_KIND_SUBGROUP, sg.subgroup)]
            pages += [
                (SEARCH_KIND_BLOG, b) for b in sg.blogs if not b.doc.metadata.is_draft
            ]
            for kind, page in pages:
                doc = page.doc
                if not (doc.metadata.blog_id.is_valid and doc.prop.h1.is_valid):
                    continue
                readme = Path(page.path) / "README.md"
                source_path = readme.relative_to(dir_root).as_posix()
                folders = Path(page.path).relative_to(dir_blogs).as_posix()
                blog_id = doc.metadata.blog_id.value
                description = doc.metadata.description
                entries.append(
                    SearchEntry(
                        kind=kind,
                        blog_id=blog_id,
                        title=" ".join(doc.prop.h1.value.split()),
                        url=build_blog_url(
                            blog_id=blog_id, domain=domain, prefix=prefix
                        ),
                        source_path=source_path,
                        github_url=_github_url(github_repo_url, source_path),
                        folders=folders.replace("/", " / "),
                        description=description.value if description.is_valid else "",
                        body=markdown_to_search_text(
                            readme.read_text(encoding="utf-8")
                        ),
                    )
                )
    return entries


def _json_for_script(data: object) -> str:
    """JSON safe inside ``<script>``: every ``<`` escaped, so no ``</script>``."""
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )


def render_search_page(entries: list[SearchEntry], title: str = "博客搜索") -> str:
    """The whole search page: HTML, CSS, JS and the index in one file."""
    css = _STATIC_PKG.joinpath("search.css").read_text(encoding="utf-8")
    js = _STATIC_PKG.joinpath("search.js").read_text(encoding="utf-8")
    data = [dataclasses.asdict(e) for e in entries]
    title_safe = _html.escape(title)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="zh-CN">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta name="robots" content="{ROBOTS_META_CONTENT}">\n'
        f'<meta name="referrer" content="{REFERRER_META_CONTENT}">\n'
        f"<title>{title_safe}</title>\n"
        f"<style>\n{css}</style>\n"
        "</head>\n"
        "<body>\n"
        '<main class="ss">\n'
        f'<h1 class="ss-title">{title_safe}</h1>\n'
        '<div class="ss-box">\n'
        '<input id="ss-q" type="search" autocomplete="off" spellcheck="false" '
        'placeholder="搜索标题、目录名、ID、正文 (按 / 聚焦, ↑↓ 选择, 回车打开)" '
        'aria-label="搜索">\n'
        '<ul id="ss-drop" class="ss-drop" role="listbox" hidden></ul>\n'
        "</div>\n"
        '<p id="ss-count" class="ss-count"></p>\n'
        '<table class="ss-table">\n'
        "<thead><tr><th>路径</th><th>标题</th><th>ID</th></tr></thead>\n"
        '<tbody id="ss-rows"></tbody>\n'
        "</table>\n"
        "</main>\n"
        f'<script id="ss-data" type="application/json">{_json_for_script(data)}</script>\n'
        f"<script>\n{js}</script>\n"
        "</body>\n"
        "</html>\n"
    )


def write_search_page(
    dir_built: Path,
    search_slug: str,
    entries: list[SearchEntry],
) -> Path:
    """
    Write ``dir_built/<search_slug>/index.html``; returns its path.

    :raises ValueError: the slug is not valid (:func:`is_valid_search_slug`).
        The message never shows the slug.
    """
    if not is_valid_search_slug(search_slug):
        raise ValueError(
            f"ULBLOG_SEARCH_SLUG must be {SEARCH_SLUG_LENGTH} characters of the "
            f"blog_id charset; generate one with `ulblog new-search-slug`."
        )
    path = dir_built / search_slug / INDEX_HTML_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_search_page(entries), encoding="utf-8")
    return path

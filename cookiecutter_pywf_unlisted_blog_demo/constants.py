# -*- coding: utf-8 -*-

"""
模块级常量. 设计参见 ``docs/blog-publishing-system-design.md``.
"""

import enum

# 57 字符 charset: base62 中去掉视觉易混淆的字符.
#   数字: 去掉 0 (像 O/o), 去掉 1 (像 l), 保留 2-9, 共 8 个
#   小写: 去掉 l (像 1), 去掉 o (像 0), 保留剩下 24 个
#   大写: 去掉 O (像 0),                 保留剩下 25 个
BLOG_ID_CHARSET = "23456789abcdefghijkmnpqrstuvwxyzABCDEFGHIJKLMNPQRSTUVWXYZ"
BLOG_ID_LENGTH = 16

# 公开上传到 R2 的扩展名白名单 — 严格 allowlist, 不在这里的文件一律不传 (挡掉
# ``.DS_Store`` / ``Thumbs.db`` / 临时文件 / 误塞进来的杂项).
# 暂定:
#   - ``.html`` 是 builder 渲染的产物.
#   - ``.png/.jpg/.webp/.svg`` 是图片资源.
#   - ``.py`` 给可下载的代码示例预留位置.
# 未来要扩 (例如 ``.gif``, ``.pdf``), 改这一个常量即可.
ALLOWED_PUBLIC_FILE_EXTS = frozenset(
    {".html", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".py"}
)

# 上面集合里"builder 从博客源目录复制到产物目录"的子集. 不含 ``.html`` 因为 HTML
# 走单独的命名约定, 见 :data:`PUBLIC_HTML_SUFFIX`.
COPYABLE_SOURCE_EXTS = ALLOWED_PUBLIC_FILE_EXTS - frozenset({".html"})

# 手写 HTML 附页的文件名后缀标记.
#
# 有些博客需要挂几张独立的静态页 (可视化, 交互式自测, 大幅路线图), 这些东西用
# markdown 表达不出来, 只能手写 HTML 放在博客源目录里跟着一起发布.
#
# **为什么不直接放开 ``.html`` 而要加一道命名约定:** ``.html`` 是最容易在工作
# 目录里堆出垃圾的扩展名 (浏览器另存的网页快照, 本地预览产物, 编辑器缓存).
# 只认这个后缀等于把"要发布的附页"变成作者的一次显式声明, 手滑掉进来的 HTML
# 一律留在本地.
#
# 附带一个好处: builder 自己渲染的正文叫 ``index.html``, 永远不可能匹配上这个
# 后缀, 所以源目录里的附页不存在覆盖正文的可能.
PUBLIC_HTML_SUFFIX = "-viz.html"

# 索引页中子博客链接列表的固定 H2 标题. 该标题永远是索引页的最后一个 section,
# 方便程序通过匹配此标题来定位子博客链接区域.
INDEX_PAGE_TOC_HEADING = "文章目录"


# YAML frontmatter 的开闭分隔符.
FRONTMATTER_DELIMITER = "---"

# blockquote 属性行格式: `> - **{key}**: {value}`.
QUOTE_FIELD_FORMAT = "> - **{key}**: {value}"

# Markdown 链接格式: `[{title}]({url})`.
LINK_FORMAT = "[{title}]({url})"

# TOC 条目格式: `- [{title}]({url})`.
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
    :class:`~cookiecutter_pywf_unlisted_blog_demo.config.Config` 读取的环境变量名.

    成员名与 ``Config`` 的字段名一一对应. 值由 ``mise.toml`` 的 ``[env]`` 提供:
    不敏感的直接写在里面, 敏感的通过 home-secret-toml 读取.
    """

    # fmt: off
    r2_bucket_name = "UBDEMO_R2_BUCKET_NAME"  #: R2 bucket 名.
    r2_domain_name = "UBDEMO_R2_DOMAIN_NAME"  #: 公开域名, 用于拼本文链接.
    r2_prefix_name = "UBDEMO_R2_PREFIX_NAME"  #: bucket 内的 key 前缀, 也是公开 URL 的路径前缀.
    r2_access_key = "UBDEMO_R2_ACCESS_KEY"  #: R2 API token 的 Access Key ID. 敏感.
    r2_secret_key = "UBDEMO_R2_SECRET_KEY"  #: R2 API token 的 Secret Access Key. 敏感.
    r2_endpoint = "UBDEMO_R2_ENDPOINT"  #: ``https://<account_id>.r2.cloudflarestorage.com``. 含账号 ID, 按敏感处理.
    # fmt: on

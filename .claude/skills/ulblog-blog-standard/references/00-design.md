# 设计与取舍

> 管辖范围：这套发布系统为什么长成现在这样，排除过哪些方案，`blog_id`、URL、索引放在哪里的理由，以及它防什么、不防什么。具体规则见各 reference：目录见 [01-repository-layout.md](01-repository-layout.md)，字段见 [02-document-contract.md](02-document-contract.md)，发布见 [13-publishing-to-r2.md](13-publishing-to-r2.md)。代码必须守住的不变量和对应的测试，见 `maintain-cookiecutter_pywf_unlisted_blog_demo-base` 的 `references/02-core-invariants.md`。

---

## 1. 目标

一句话：**单篇好分享，整体难发现。**

- **好分享**：拿到链接的人直接打开一个排好版的页面，不登录、不注册、不申请权限。
- **难发现**：拿到一条链接，没有任何办法顺藤摸瓜找到其他文章。站点不能像传统博客：没有首页、没有归档、没有 RSS，没有任何可枚举的结构。

这是 obscurity，不是 security，设计上明说这一点，叫它**弱公开**。任何公开 URL 迟早会被爬到、被收录、被转贴到别处，单篇泄露是可以接受的。设计要防的是有人一次性系统地拿走整个合集。

读者有时想按顺序读一个系列，所以内容组织成 group / subgroup / blog 三级，只有 subgroup 这一层提供可分享的目录页。分享一个 subgroup 链接，等于分享这一个系列，不多给一篇。

---

## 2. 排除过的方案

- **公开的 wiki 空间或公开 Git 仓库。** 入口是一棵目录树，从任何一页往上一级就看见全部。而且把控制权交回给厂商，它的公开链接规则随时可能变。
- **PDF。** 最容易被转发、再上传、打包。网页复制起来更麻烦，尤其在手机上，这份摩擦是想要的。
- **传统静态博客站。** 一旦有首页或归档，树就回来了。哪怕是一个空首页，也会引来脚本去探测结构。

---

## 3. 为什么是 Cloudflare R2

存储要满足四点：URL 公开、不用认证；只能按精确 key 取对象、不能列目录；长尾的冷门页面几乎零成本；协议标准、可迁移。

R2 满足这四点。它说 S3 协议，egress 免费，而决定性的一点是：**公开的 R2 bucket 不允许列出内容**（[Cloudflare 文档](https://developers.cloudflare.com/r2/buckets/public-buckets/)）。匿名访问者只能 `GET` 一个精确的 key，列目录要走带 API 凭证的认证端点。没有这一点，什么命名方案都没用，一次 list 就把全部 key 交出去了。AWS S3 要达到同样效果，得配一条只给 `s3:GetObject` 不给 `s3:ListBucket` 的 bucket policy，再加 Block Public Access 和 ACL 设置，每一处都可能配错。

---

## 4. URL 与远端布局

本地的 `blogs/` 保留对作者有意义的结构。远端把这些全部丢掉：按主题分 prefix 会泄露每个主题有几篇，也会缩小要猜的空间。每个页面只有一个以 `blog_id` 命名的扁平目录：

```text
<bucket>/<prefix>/<blog_id>/index.html
<bucket>/<prefix>/<blog_id>/index.md
<bucket>/<prefix>/<blog_id>/architecture.svg
<bucket>/<prefix>/_vendor/mermaid@<版本号>/mermaid.min.js   (全站共享，只在有图时上传)

https://<domain>/<prefix>/<blog_id>/index.html
```

**一页一个目录**，图片引用就很自然：`README.md` 旁边的 `![](architecture.svg)` 变成 `index.html` 旁边的 `<img src="architecture.svg">`，什么都不用改写，本地预览和线上一致。删掉一篇的目录，它的图片也一起没了。代价是图片 URL 里带着 `blog_id`，泄露一张图就能找回那一篇。这是接受的，因为单篇泄露本来就接受。

**Group 页永不构建**，prefix 根上也什么都不发布：没有 `index.html`、没有 sitemap、没有 RSS、没有 `robots.txt`。没有 `robots.txt` 是故意的：它本身就是一份公开的目录清单。

**唯一的例外是 `_vendor/`。** 有 mermaid 图的页面要加载 mermaid.js（约 3.5 MB）。它随包附带一份固定版本，构建时写到 `<prefix>/_vendor/mermaid@<版本号>/mermaid.min.js`，所有页面共用这一份，浏览器下载一次就缓存。这样做的理由：

- **不依赖第三方 CDN。** 读者打开页面不会请求别的站点，国内也能正常显示。
- **不违背核心规则。** 这个文件是第三方代码，不含任何文章信息，猜到它的地址也找不到任何一篇博文。`_vendor` 不可能是合法的 `blog_id`（`_` 不在字符集里），不会和页面目录冲突。
- **为什么不每篇各放一份。** 每份 3.5 MB，又换不来任何隐私上的好处，是过度设计。
- **路径带版本号。** 同一路径下的内容永不改变，所以上传时带永久缓存头。升级 mermaid 换新路径；旧版本的文件留在 R2 上，`delete-orphans` 从不删除 `_vendor/` 下的任何东西。

`_vendor/` 只放与文章无关的第三方文件。往里放任何依赖文章内容的东西（清单、某个系列的共享资源）都是设计变更。

**noindex 是刻意的。** 每个 HTML 页都带 `<meta name="robots" content="noindex,nofollow">` 和 `<meta name="referrer" content="no-referrer">`。`index.md` 和图片带不了 meta，要覆盖它们，可选在自定义域名上加一条响应头规则，见 [13-publishing-to-r2.md](13-publishing-to-r2.md) 第 7 节。页面带 Open Graph 标签（`og:url` 只是本页自己的 URL），所以贴进聊天软件有标题和摘要的预览，这不会多暴露任何一页。

---

## 5. markdown 原文与 AI 伴读

每个页面目录里还有一份 `index.md`（源 README 去掉本地链接行），每页都带一个 AI 伴读链接。两者都不扩大一条链接能看到的范围：

- `index.md` 和 `index.html` 在同一个不可猜的 `blog_id` 下，内容相同。博文的 markdown 不链接别的博文；subgroup 的 markdown 只列它页面上本来就列的那几篇。
- AI 伴读链接把提示词放在 URL fragment 里，浏览器从不把 fragment 发给服务器，页面也不发 `Referer`。博文的提示词只指向自己的 `index.md`；subgroup 的只指向本系列的篇目。
- 只有名叫 `index.md` 的文件会发布。博文旁边的其他 `.md`，例如 `_plan.md`，留在本地。

提示词指向 markdown 而不是 HTML：chatbot 读纯文本更可靠、更便宜。

本地链接行（`🔗 <url> <!-- local-link -->`）为什么存在、为什么只由构建写，见 [02-document-contract.md](02-document-contract.md) 第 7 节。

---

## 6. `blog_id`

`blog_id` 是一篇博文或一个 subgroup 的永久身份，和标题、路径、内容都解耦：改名、移动、重写都不改它。**一旦分配就永不改变**，退役的 `blog_id` 也永不给别的博文用，因为读者手里可能还拿着旧链接，会悄无声息地拿到别的内容。

**为什么不用 10 位数字。** 大约 9 × 10⁹ 个值，约 2³³。按 R2 大约每百万次读 0.36 美元算，扫完整个空间几千美元，一个想拿走全部合集的竞争者付得起。

**为什么不用 UUID。** 122 bit 绰绰有余，但 36 个字符的链接太丑。

**选择：16 个字符，字母表 57 个字符**，类似视频 ID 的风格。从 base62（`0-9A-Za-z`）出发，去掉容易看错的：数字里的 `0` 和 `1`，小写的 `l` 和 `o`，大写的 `O`。剩 8 + 24 + 25 = 57 个字符，16 × log₂(57) ≈ 93 bit，远超暴力枚举的范围。让出这两个 bit，是为了读者念出链接或手抄时不混淆字符。字母表定义在 `cookiecutter_pywf_unlisted_blog_demo/constants.py` 的 `BLOG_ID_CHARSET`。

**ID 由 `secrets` 生成，从不手编。** `ulblog repair-blog-ids` 只给**缺失**的 `blog_id` 补值，合法的一个都不动；遇到**不合法**的值（几乎都是已发布 ID 的笔误：多一个、少一个、换了一个字符）它拒绝执行并显示那个坏值，由作者对照 `git log` 手动改回原值。自动换一个新 ID 会把这篇挪到新 URL，旧页面带着过期内容继续挂着，之后一次 `delete-orphans` 就让读者手里的所有链接失效。两个文件共用一个 `blog_id` 时它同样拒绝执行。

**没有退役 ID 的登记表。** 93 bit 的熵下，新 ID 撞上退役 ID 不是现实风险。这是拍过板的决定。

---

## 7. 图片不做处理

图片是文件：放在博文目录里，原名拷到它的 `<blog_id>/` 目录。构建不压缩、不转格式、不缩放，放进来之前自己压好。对已经优化过的图片再编码一次常常反而更大；响应式多尺寸对一个只打开一次的读者几乎省不了什么。规则见 [06-assets.md](06-assets.md)。

---

## 8. 索引放在哪里

作者需要一份完整的索引：有多少篇、哪些系列、发布了什么。这份索引**永远不能进 bucket**，因为它正是设计要避免的那个系统性入口。它留在本地：仓库里的 `README.md`，以及每次构建写进 `.claude/skills/ulblog-search/` 的 `llms.txt` 和 `llms-full.txt`，让 agent 能检索全部博文，而 bucket 里从不存在一份清单。

同理，**博客源仓库必须是私有的。** 一个公开的源仓库就是一份完整目录：所有 `blog_id`、所有标题、所有草稿。本仓库只是模板的演示，由它生成的真实博客仓库一律设为 private。

**唯一的例外：私人搜索页。** 作者自己要在手机、别的电脑上按标题、简介、目录名搜索全部文章（不搜正文，见 [13-publishing-to-r2.md](13-publishing-to-r2.md) 第 6 节），所以构建可以额外生成一个搜索页，发布到 `<prefix>/<slug>/index.html`。它列出所有已发布的页面，是全站唯一能通向所有文章的页面，只靠地址保护：

- slug 是 20 位随机字符（`blog_id` 同一套字符集，约 117 bits），猜不到，也不可能和 `blog_id` 撞名。它只写在不进 git 的 `mise.local.toml` 里，构建日志和 dry-run 里一律显示成 `<search-page>`，只有用户自己跑的真上传会在最后打印完整地址。
- 风险只在地址泄露，例如浏览器历史同步、截图、误贴给别人。一旦泄露，地址暴露的就是整个合集，直到换 slug。**换 slug** 的做法：`ulblog new-search-slug` 生成新的，写进 `mise.local.toml`，重新构建、部署，再跑 `delete-orphans`，旧搜索页作为孤儿被删除。旧 slug 没重新构建就部署，会被拒绝。
- 页面带 `noindex,nofollow` 和 `no-referrer`，不加载任何外部资源，从它点出去的链接不带 `Referer`。
- 不设 `ULBLOG_SEARCH_SLUG` 就没有搜索页。这是作者 2026-12-11 权衡后的决定；除它之外，任何列出多篇文章的页面仍然是设计变更。

如果某个读者需要一份精选合集，就为他建一个 subgroup：它的页面有自己不可猜的 `blog_id`，只列选中的那几篇。

---

## 9. 术语

| 术语 | 含义 |
| :--- | :--- |
| 强公开 | URL 可枚举，暴露一个就暴露全部。公开仓库、公开 wiki 空间、传统博客。 |
| 弱公开 | URL 不可枚举，单篇可分享，整体难发现。本设计的目标。 |
| 孤儿对象 | bucket 里已经没有本地博文产出它的对象：删掉的博文目录、被替换的图片、改成 draft 的博文。用 `delete-orphans` 有意识地清理，从不自动清理。 |
| draft | front matter 里 `draft: true` 的博文，不构建、不发布，见 [02-document-contract.md](02-document-contract.md) 第 4 节。 |

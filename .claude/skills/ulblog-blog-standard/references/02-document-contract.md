# 三种 README 的字段契约

> 管辖范围：YAML front matter、H1、索引页的结构，构建时自动加到页面上的东西，以及可以直接照抄的模板。目录怎么摆见 [01-repository-layout.md](01-repository-layout.md)，正文怎么写见 [04-writing-style.md](04-writing-style.md)。为什么这样设计见 [00-design.md](00-design.md)。

三种 README.md 对应三种层级，格式各不相同。合规与否以 `mise run ulblog-check-all` 为准，单个文件哪个字段出了问题用 `.venv/bin/ulblog log <path>` 看。

一句话概括：**结构化的东西全在 front matter 里，H1 下面只有作者写的正文。**

---

## 1. Group README

只有 H1 和正文，**没有** YAML front matter，不参与构建。

```markdown
# 示例分组

这一组放的是 ... 相关的系列.
```

不放任何结构化字段，因为 group 不需要被程序处理，也不应该被发布。不要列出下级 subgroup。

---

## 2. SubGroup README

一个博客系列的索引页，参与构建并发布为 HTML。

````markdown
---
blog_id: FuGJGUQsbWRiHawb
description: "一两句话说明这个系列讲什么."
created_at: "2026-11-29"
updated_at: "2026-11-29"
---

# 示例主题一

系列介绍 ...

## 文章目录

- [第一篇博文的 H1](https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/<blog_id>/index.html)
- [第二篇博文的 H1](https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/<blog_id>/index.html)
````

结构说明：

- **YAML front matter**：`blog_id`、`description`、`created_at`、`updated_at`。SubGroup 没有 `author`。
- **H1**：系列名称。
- **正文**：对该系列的简要介绍。H1 和正文之间不放任何元数据。
- **`## 文章目录`**：由 `update-subgroup`（`mise run ulblog-build-real-run` 的第二步）从本 subgroup 下的博文按目录名顺序重写，链接由 `blog_id` 加配置里的域名和 prefix 算出，**不要手改**。`blog_id` 或 H1 还不合法的博文、`draft: true` 的博文不会进目录。发布出去的页面上，这一节在构建时按同一套选篇规则重新生成（和 AI 伴读提示词一致），README 里这份是给本地阅读的。

位置约束：**`## 文章目录` 必须是最后一个 section**，它下面不再有别的 H2。

新建 SubGroup README 用 `.venv/bin/ulblog init subgroup blogs/<group>/<subgroup> --description="..."`。它直接生成 `blog_id`，`created_at` 和 `updated_at` 填今天，H1 先用目录名，之后手改。不给 `--description` 时写成 `description: ""`，`check` 会一直报它，直到填上。

---

## 3. Blog README

单篇博文，参与构建并发布为 HTML。

````markdown
---
blog_id: KiD5drreWe3gqKtd
description: "1 到 2 句话描述本文讲什么."
author: "UbdemoAuthor"
created_at: "2026-11-29"
updated_at: "2026-11-29"
---

# 示例文章一: Markdown 渲染特性一览

开篇导语 ...

## 1. 第一节

...

---

## 2. 第二节

...
````

结构说明：

- **YAML front matter**：`blog_id`、`description`、`author`、`created_at`、`updated_at`。
- **H1**：博文标题，规则见 [03-heading.md](03-heading.md)。
- **正文**：紧跟 H1，开篇导语直接开始。页面顶部的目录只收录 H2，由渲染器自动生成。

新建 Blog README 用 `.venv/bin/ulblog init blog blogs/<group>/<subgroup>/<NN>-<slug> --description="..."`（`--author` 默认 `UbdemoAuthor`）。手写也可以：`blog_id:` 留空，其余照上面的模板。

---

## 4. 字段的填写规则

front matter 的字段**顺序固定**：`blog_id`、`description`、`author`（仅 blog）、`created_at`、`updated_at`，可选的 `draft` 放最后。工具回写时（repair、update-subgroup）会按这个顺序和下面的引号规则重新规整 front matter，正文一个字节都不动。

**引号**。`blog_id` 写裸值；其余字段一律用双引号包起来。`description` 里经常有冒号、逗号这类会让 YAML 出错的字符，加引号最省心；值里要出现双引号时写成 `\"`。日期不加引号 YAML 也认，但工具回写时会加上。

| 字段 | 存什么 | 谁写 | 什么时候变 |
| :--- | :--- | :--- | :--- |
| `blog_id` | 16 位随机 ID，决定公开 URL | `init` 生成，或留空让 `repair-blog-ids` 生成 | **有值后永不修改** |
| `description` | 一到两句话：这篇（这个系列）讲什么 | 作者 / agent | 内容方向变了才改 |
| `author` | 页面上显示的作者名，仅 blog | `init`（默认 `UbdemoAuthor`），或手写 | 基本不变 |
| `created_at` | `YYYY-MM-DD`，文档创建那天 | `init` 填今天，或手写 | **永不改** |
| `updated_at` | `YYYY-MM-DD`，正文最后一次改动那天 | `init` 填今天；之后每次改正文时手动改成当天 | 正文（H1 或 body）变了就改 |
| `draft` | 可选，`true` 表示草稿，不写就不是草稿 | 作者 | 写完要发布时删掉这一行 |

**`blog_id`**。手写新文件时**留空**，写成 `blog_id:` 后面不跟任何东西，`repair-blog-ids`（`mise run ulblog-build-real-run` 的第一步）会生成并回写。**已经有值的永远不要修改**，它决定了页面的公开 URL，改了等于让已发布的链接失效。删掉的博文，它的 `blog_id` 也不能再给别的博文用。值被误改成不合法时，`repair-blog-ids` 拒绝执行并显示坏值，不会替你换新 ID：对照 `git log` 手动改回原值。

**`description`**。一到两句话。系列博文的 `description` 抄 `_plan.md` 篇目总览表里 `description` 列那句，改了就两边一起改。构建时它显示在页面标题下面，也进 `<meta name="description">` 和 `og:description`（贴进聊天软件时的预览摘要），所以要能单独读懂。空串 `""` 是 INVALID，`check` 会报。

**`author`**。默认 `UbdemoAuthor`，除非用户另有指定。

**`created_at` 与 `updated_at`**。只改 front matter（例如修正 `description`）或只由工具重算 `## 文章目录`，不算正文改动，`updated_at` 可以不动。改错别字也是改正文，改成当天。`check` 拒绝 `updated_at` 早于 `created_at`、拒绝未来的日期；博文 README 的正文相对 git `HEAD` 变了而 `updated_at` 没变时，`check blogs` 给出警告（不算失败）。

**`draft`**。写 `draft: true` 的博文不构建、不发布，不进本 subgroup 的 `## 文章目录` 和 AI 伴读提示词，也不进 `llms.txt`；但它照样分配 `blog_id`、照样被 `check` 校验。不写这个字段就不是草稿。已经发布的博文改成 draft，重新构建后再跑 `delete-orphans`，就从 R2 上撤下来了（见 [13-publishing-to-r2.md](13-publishing-to-r2.md) 第 5 节）。

**本地链接行：只由构建写，永远不要手写或改动。** 每次 `build` 在渲染前，把本页的公开链接写到 H1 正下方（前后各空一行），已有的就按当前配置刷新：

```markdown
# 示例文章一: Markdown 渲染特性一览

🔗 <https://<domain>/<prefix>/<blog_id>/index.html> <!-- local-link -->

正文...
```

它是给在本地打开 README 的人看的：Quick Look、VS Code、Typora、GitHub 预览里都能直接点开，末尾的 `<!-- local-link -->` 注释是识别标记，预览里看不见。它**不会发布**：构建会把它从 `index.html` 和 `index.md` 里去掉。程序从不读它，页面上的链接始终由 `blog_id` 加配置现算。写新文章时不用管它，还没构建过的文件没有这一行，不算错误。还没构建时要拿链接，跑 `mise exec -- .venv/bin/ulblog build-blog-url <blog_id>`。不放在 front matter 里，是因为 markdown 预览把 front matter 的值显示成纯文本，点不了。

---

## 5. 构建时自动加到页面上的东西

下面这些只出现在构建产物里，**永远不要手写进 README.md**：

- **页面信息卡片**，插在 H1 正下方，一张卡片里依次是：
    - 一列信息：主题（`description`）、作者、发布于（`created_at`）、更新于（`updated_at`）、本文链接（SubGroup 页叫本系列链接）。front matter 里为空或不合法的字段那一行不显示。
    - **AI 伴读**，作为最后一行，带 `📖🤖 AI 伴读` 徽标的彩色渐变行。
    - 一排按钮：`ID <blog_id>`（点了复制 ID）、`Copy link`（复制本页链接）、`Copy raw link`（复制本页 markdown 原文的链接）、`Copy share text`（把 H1 加上面那列信息拼成一段 markdown 复制，用来发给别人；不含 AI 伴读那一行）、`raw ↗`（打开原文）。
- **AI 伴读的提示词**：博文页写「用 AI 读这篇文章, 或者边读边问」，提示词只指向这篇自己的 `index.md`；SubGroup 页写「让 AI 带你读完这个系列」，提示词列出本系列每一篇非 draft 博文的 `index.md`，篇目和页面上的 `## 文章目录` 完全一致。提示词定义在 `cookiecutter_pywf_unlisted_blog_demo/constants.py`。
- **`index.md`**，和 `index.html` 放在同一个 `<blog_id>/` 目录，是源 README.md 的拷贝（去掉本地链接行，其余逐字不变），一起发布到 R2，给 AI 和 raw 按钮读。front matter 也在里面，所以 `description` 和 `author` 会被公开读到，写的时候当作公开内容。
- **`<head>` 里的标签**：`<meta name="robots" content="noindex,nofollow">`、`<meta name="referrer" content="no-referrer">`、Open Graph 标签（`og:title` 是页面标题，`og:description` 取 `description`，`og:type` 是 `article`，`og:url` 是本页自己的 URL），以及指向 `index.md` 的 `<link rel="alternate" type="text/markdown">`。只有含 mermaid 块的页面才加载 mermaid.js。

**手写 AI 伴读链接是 INVALID。** 正文里出现 `https://mini-tools.easyscalecloud.com/tools/chatbot-deeplink-fallback#q=` 这个前缀，parser 会把 `body` 标成 INVALID，`check` 报错。构建已经加了，再手写一份只会重复、而且会过期。

同理，不要在正文开头手写作者、日期、链接这类元信息，也不要手写「让 AI 带你读」之类的引导语，页面头部已经有了。

`_plan.md` 和博客目录下的任何其他 `.md` 都**不会**被拷贝或发布，只有 README.md 以 `index.md` 的名字出去。

---

## 6. Data Model

Pydantic 模型定义在 `cookiecutter_pywf_unlisted_blog_demo/models.py`：`metadata`（front matter 字段）和 `prop`（H1、正文，SubGroup 还有 `toc`）。每个字段都是 `DocField`，携带三态（`MISSING` / `INVALID` / `VALID`）：parser 永远成功、永远返回结果，由上层决定怎么处理。这就是 `ulblog log` 能把每个字段的状态都打出来的原因。

---

## 7. 设计动因

- **结构化字段全放 front matter**：程序一次 YAML 解析就拿到，在 GitHub 上也不会混进正文；正文只剩作者写的东西，渲染器不用猜哪段是元数据。
- **本地链接行存一份，但只由构建维护、从不发布**：在本地打开 README 时能直接点开页面，用 Alfred 之类的文件搜索就够了，不必另建索引。冗余的风险是过期，所以人不手写，构建每次都刷新；程序也从不读它，链接始终由 `blog_id` 加配置现算。域名或 prefix 变了，重新构建一次所有 README 就都更新了。
- **页面头部和 AI 伴读由构建生成**：每页一致，提示词改了只改 `constants.py` 一处。
- **`index.md` 只发 README 本身**：AI 读原文比读 HTML 便宜可靠；规划笔记、草稿不会因此泄露。
- **Group 没有 front matter**：它不参与构建，不会被发布。

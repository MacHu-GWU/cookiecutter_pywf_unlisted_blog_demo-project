---
name: ulblog-blog-standard
description: "本仓库 unlisted blog 的设计、决策与规范的唯一权威来源。当撰写、修改、审阅、统稿 blogs/ 目录下的博文或 SubGroup 索引页，或想知道这套系统为什么这样设计、怎么从零上手、怎么配置并发布到 Cloudflare R2 时使用，覆盖设计取舍、目录与文件命名、三种 README 的字段契约（含 draft）、标题层级、写作风格、Mermaid 校验、资源文件规则、系列规划文件 _plan.md、以 subgroup 为单位的整系列统稿判据、日常流程与 R2 发布。"
allowed-tools:
  - Read
  - Write
  - Edit
  - Grep
  - Glob
  - Bash(mise run ulblog-check-*)
  - Bash(.venv/bin/ulblog log *)
  - Bash(.venv/bin/ulblog list *)
  - Bash(.venv/bin/ulblog check *)
---

# Unlisted Blog 设计与写作规范

本 skill 是这套系统的设计、决策和规范唯一集中的地方，Sphinx 文档只保留 API 参考。正文全部在 `references/` 下，一份管一段边界。**本文不复述规则**，只做两件事：指路，以及列出不读 reference 也不能踩的红线。

规则和代码冲突时以代码和 `mise run ulblog-check-all` 的结果为准，然后回来修正 reference。代码内部怎么实现、测试怎么守住不变量，见 `maintain-cookiecutter_pywf_unlisted_blog_demo-base`。

## 读哪份

| 你要做的事 | 读 |
| :--- | :--- |
| 想知道为什么这样设计：弱公开、R2、`blog_id`、URL 布局、索引放哪 | [00-design.md](references/00-design.md) |
| 新建 group / subgroup / 博客目录，起目录名 | [01-repository-layout.md](references/01-repository-layout.md) |
| 写或改任何一份 README.md 的 YAML front matter，或想知道构建会往页面上加什么 | [02-document-contract.md](references/02-document-contract.md) |
| 定标题、调层级 | [03-heading.md](references/03-heading.md) |
| 写正文 | [04-writing-style.md](references/04-writing-style.md) |
| 写或改 mermaid 代码块 | [05-mermaid.md](references/05-mermaid.md) |
| 加图片、代码附件、`*-viz.html` 附页 | [06-assets.md](references/06-assets.md) |
| 规划一个系列，写或读 `_plan.md` | [07-series-plan.md](references/07-series-plan.md) |
| 在固定 subgroup 上下文里写系列博文，或生成 `/ulblog-sg-<subgroup>` 指针 skill | [08-subgroup-writer.md](references/08-subgroup-writer.md) |
| 统稿：整个 subgroup 合起来看的一次精修 | [09-series-revision.md](references/09-series-revision.md) |
| 统稿时要拿哪些维度去问作者 | [10-revision-dimensions.md](references/10-revision-dimensions.md) |
| 收工前复查 | [11-checklist.md](references/11-checklist.md) |
| 第一次上手，或想知道从写一篇到上线的先后顺序 | [12-workflow.md](references/12-workflow.md) |
| 配置 Cloudflare R2 与 `mise.toml`、构建、部署、清理孤儿、下线一篇 | [13-publishing-to-r2.md](references/13-publishing-to-r2.md) |

写一篇全新博文，顺序是 `02-document-contract` → `03-heading` → `04-writing-style`，收工时 `11-checklist`。

统稿一整个系列，`09-series-revision` 是主线，它会在需要的地方把你引到别的 reference。

## 日常操作对应的 skill

这些 skill 只讲流程，判据一律回本规范：

| Skill | 动作 | 主要依据 |
| :--- | :--- | :--- |
| `/ulblog-plan` | 规划一个系列，产出 `_plan.md` | `07-series-plan` |
| `/ulblog-write` | 按 `_plan.md` 写系列里的一篇，并回写状态 | `02` + `03` + `04` |
| `/ulblog-revise` | 统稿一整个系列 | `09-series-revision` |
| `/ulblog-write-blog` | 写任意一篇博文：先读已有博文、头脑风暴再落稿 | `02` + `03` + `04` |
| `/ulblog-init-sg` | 为指定 subgroup 生成 `/ulblog-sg-<subgroup>` 上下文指针 skill | `08-subgroup-writer` |
| `/ulblog-update-index` | 批量补 `blog_id`、重算所有 `## 文章目录` | `02-document-contract` |
| `/ulblog-cloud-maintain` | 构建与发布到 R2：先 dry-run，再由用户自己跑 real-run | `13-publishing-to-r2` + `ulblog-cli` |
| `/ulblog-cli` | `ulblog` CLI 与 `ulblog-*` mise 任务的用法 | |

前三个靠 subgroup 目录下的 `_plan.md` 交接：`ulblog-plan` 创建它，`ulblog-write` 按它写并回写状态，`ulblog-revise` 拿它当基准诊断、再把结论写回去。

## 红线

以下几条不读 reference 也绝不能踩：

1. **已有值的 `blog_id` 永不修改，`created_at` 也永不修改。** 新建博客留空 `blog_id:`（或用 `ulblog init` 直接生成），`mise run ulblog-build-real-run` 的第一步会补上；已有值被误改时它拒绝执行，手动改回原值。
2. **元数据只写在 YAML front matter 里**（`blog_id`、`description`、`author`、`created_at`、`updated_at`，可选的 `draft`），H1 下面直接是正文。改了正文就把 `updated_at` 改成当天。
3. **页面头部（作者、日期、按钮）、AI 伴读、本页链接都由构建生成，不手写。** 正文里出现手写的 AI 伴读链接，`check` 判为 INVALID。
4. **`## 文章目录` 永远是 SubGroup 索引页的最后一个 section，由 `mise run ulblog-build-real-run` 生成，不手改。**
5. **动过 mermaid 代码块，收工前必须跑 `mise run ulblog-check-mermaid` 且退出码为 0。**
6. **H1 只允许逗号和冒号**，不允许破折号、引号、方括号。

另有一条**建议**（不是红线，也不是检查项）：不要手写指向其他博文的链接，理由见 [04-writing-style.md](references/04-writing-style.md) 第 6 节。偶尔为了读者有意加一条是可以的。

## 例外怎么算

某个系列刻意不遵守本规范的某一条时，写进那个 subgroup 的 `_plan.md` 第 4 节「刻意偏离」，那是用户拍过板的决定，不要拿本规范去「修正」。没被显式覆盖的部分，仍然全部生效。

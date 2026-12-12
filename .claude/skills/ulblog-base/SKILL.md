---
name: ulblog-base
description: "本仓库 unlisted blog 的设计、决策与规范的唯一权威来源，也是 ulblog-* skill 家族的公共底座。当撰写、修改、审阅、统稿 blogs/ 目录下的博文或 SubGroup 索引页，或想知道这套系统为什么这样设计、流水线怎么走、怎么配置并发布到 Cloudflare R2、某个 ulblog 命令怎么用时使用，覆盖设计取舍与两个刻意的例外、构建与部署流水线、目录与文件命名、三种 README 的字段契约（含 draft）、标题层级、资源文件、Mermaid 校验、写作风格、收工清单、系列规划文件 _plan.md、整系列统稿判据、R2 运维与 CLI 参考。"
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

# Unlisted Blog 设计与规范

本 skill 是这套系统的设计、决策和规范唯一集中的地方，Sphinx 文档只保留 API 参考。正文全部在 `references/` 下，一份管一段边界，按依赖顺序编号：后面的可以引用前面的，前面的从不依赖后面的理由或定义。**本文不复述规则**，只做三件事：指路、说明每个 invoker skill 读哪些 reference、列出不读 reference 也不能踩的红线。

规则和代码冲突时以代码和 `mise run ulblog-check-all` 的结果为准，然后回来修正 reference。代码内部怎么实现、测试怎么守住不变量，见 `maintain-cookiecutter_pywf_unlisted_blog_demo-base`。

## 读哪份

| 编号 | 文件 | 你要做的事 |
| :--- | :--- | :--- |
| 00 | [00-design.md](references/00-design.md) | 想知道为什么这样设计：核心规则与两个刻意的例外、R2、URL 布局、`blog_id`、索引放哪、noindex 与 AI 伴读 |
| 01 | [01-pipeline.md](references/01-pipeline.md) | 跑任何 `ulblog` 任务之前：流水线、dry-run / real-run、构建清单与拒绝条件、agent 能跑什么、配置从哪来、从零上手 |
| 02 | [02-repository-layout.md](references/02-repository-layout.md) | 新建 group / subgroup / 博客目录，起目录名 |
| 03 | [03-document-contract.md](references/03-document-contract.md) | 写或改任何一份 README.md 的 YAML front matter，或想知道构建会往页面上加什么 |
| 04 | [04-heading.md](references/04-heading.md) | 定标题、调层级 |
| 05 | [05-assets.md](references/05-assets.md) | 加图片、代码附件、`*-viz.html` 附页 |
| 06 | [06-mermaid.md](references/06-mermaid.md) | 写或改 mermaid 代码块 |
| 07 | [07-writing-style.md](references/07-writing-style.md) | 写正文 |
| 08 | [08-checklist.md](references/08-checklist.md) | 单篇收工前复查 |
| 09 | [09-series-plan.md](references/09-series-plan.md) | 规划一个系列，写或读 `_plan.md`；系列类型与读者水位 |
| 10 | [10-subgroup-writer.md](references/10-subgroup-writer.md) | 在固定 subgroup 上下文里写系列博文，或生成 `/ulblog-sg-<subgroup>` 指针 skill |
| 11 | [11-series-revision.md](references/11-series-revision.md) | 统稿：整个 subgroup 合起来看的一次精修 |
| 12 | [12-revision-dimensions.md](references/12-revision-dimensions.md) | 统稿时要拿哪些维度去问作者 |
| 13 | [13-r2-operations.md](references/13-r2-operations.md) | 配置 Cloudflare R2、部署、清理孤儿、启用或轮换私人搜索页 |
| 14 | [14-cli-reference.md](references/14-cli-reference.md) | 查 `ulblog` 命令、flag、JSON 字段、退出码 |

写一篇全新博文，顺序是 `03-document-contract` → `04-heading` → `07-writing-style`，收工时 `08-checklist`。统稿一整个系列，`11-series-revision` 是主线，它会在需要的地方把你引到别的 reference。

## invoker skill

这些 skill 只讲流程和自己的交互方式，判据一律回本 skill：

| Skill | 动作 |
| :--- | :--- |
| `/ulblog-plan` | 规划一个系列，产出 `_plan.md` 和 SubGroup README |
| `/ulblog-write` | 按 `_plan.md` 写系列里的一篇，并回写状态 |
| `/ulblog-write-blog` | 写任意一篇博文：先读已有博文、头脑风暴再落稿 |
| `/ulblog-revise` | 统稿一整个系列 |
| `/ulblog-init-sg` | 为指定 subgroup 生成 `/ulblog-sg-<subgroup>` 上下文指针 skill |
| `/ulblog-update-index` | 批量补 `blog_id`、重算所有 `## 文章目录`、校验 |
| `/ulblog-cloud-maintain` | 带用户构建、部署、清理孤儿、轮换搜索页 slug：agent 跑 dry-run，写 R2 的 real-run 交给用户 |
| `/ulblog-cli` | 查 `ulblog` CLI 与 `ulblog-*` mise 任务的用法 |
| `/ulblog-search` | 从已发布的博文里查资料回答问题（只读） |

前三个靠 subgroup 目录下的 `_plan.md` 交接：`ulblog-plan` 创建它，`ulblog-write` 按它写并回写状态，`ulblog-revise` 拿它当基准诊断、再把结论写回去。要发布时交给 `ulblog-cloud-maintain`。

### 每个 invoker 读哪些 reference

| Skill | 必读 | 视情况读 |
| :--- | :--- | :--- |
| `/ulblog-plan` | 02、04、09 | |
| `/ulblog-write` | 03、04、07、08、09 | 05（加图片或附页时）、06（动 mermaid 时） |
| `/ulblog-write-blog` | 02、03、04、07、08 | 05（加图片或附页时）、06（动 mermaid 时）、10（从 `/ulblog-sg-<subgroup>` 进来时） |
| `/ulblog-revise` | 08、09、11、12 | |
| `/ulblog-init-sg` | 02、10 | |
| `/ulblog-update-index` | 01、03 | 14（查命令细节时） |
| `/ulblog-cloud-maintain` | 01、13 | 14（查命令细节时） |
| `/ulblog-cli` | 01、14 | |
| `/ulblog-search` | 无，只读它自己目录下的 `llms.txt` | |

00 不在任何 invoker 的必读里：它只回答「为什么」，有人问起或要改设计时再读。

## 红线

以下几条不读 reference 也绝不能踩：

1. **已有值的 `blog_id` 永不修改，`created_at` 也永不修改。** 新建博客留空 `blog_id:`（或用 `ulblog init` 直接生成），`mise run ulblog-build-real-run` 的第一步会补上。已有值被误改成不合法的值时，它拒绝执行，手动改回原值；被误改成另一个看起来合法的值时，**没有任何工具能发现**，提交前用 `git diff` 看一眼 `blog_id` 那一行。
2. **元数据只写在 YAML front matter 里**（`blog_id`、`description`、`author`、`created_at`、`updated_at`，可选的 `draft`），H1 下面直接是正文。正文有实质改动就把 `updated_at` 改成当天。
3. **页面头部（作者、日期、按钮）、AI 伴读、本页链接、本地链接行都由构建生成，不手写。** 正文里出现手写的 AI 伴读链接，`check` 判为 INVALID。
4. **`## 文章目录` 永远是 SubGroup 索引页的最后一个 section，由 `mise run ulblog-build-real-run` 生成，不手改。**
5. **动过 mermaid 代码块，收工前必须跑 `mise run ulblog-check-mermaid` 且退出码为 0。**
6. **H1 只允许逗号和冒号**，不允许破折号、引号、方括号。
7. **写 R2 的 real-run agent 永远不跑**（`ulblog-deploy-real-run`、`ulblog-all-real-run`、`ulblog-delete-orphans-real-run`，以及 CLI 的 `publish --real-run`、`delete-orphans --real-run`），只把命令打印给用户。本地构建 agent 可以跑。完整说法见 `01-pipeline` 第 7 节。
8. **核心规则：一条链接只打开它自己那一页。** 加根页面、sitemap、RSS、group 页、系统自动加的跨页链接、可枚举的 R2 key，都是设计变更，先问用户。两个刻意的例外见 `00-design` 第 1 节。

另有一条**建议**（不是红线，也不是检查项）：不要手写指向其他博文的链接，理由见 [07-writing-style.md](references/07-writing-style.md) 第 6 节。偶尔为了读者有意加一条是可以的。

## 例外怎么算

某个系列刻意不遵守本规范的某一条时，写进那个 subgroup 的 `_plan.md` 第 4 节「刻意偏离」，那是用户拍过板的决定，不要拿本规范去「修正」。没被显式覆盖的部分，仍然全部生效。

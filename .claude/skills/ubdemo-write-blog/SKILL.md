---
name: ubdemo-write-blog
description: "写任意一篇博文的通用助手：先用 ubdemo list 读已有博文拿上下文，与用户头脑风暴定角度和结构，再按 ubdemo-blog-standard 落稿、校验、更新索引。当用户要写一篇讲 xxx 的博客、想先聊聊选题再写时使用。触发词例如「写一篇博客」「我想写一篇讲 xxx 的」「帮我头脑风暴一篇新博文」。"
argument-hint: "[主题描述, 或 <group>/<subgroup>]"
allowed-tools:
  - Read
  - Write
  - Edit
  - Glob
  - Grep
  - AskUserQuestion
  - Skill
  - Bash(.venv/bin/ubdemo list *)
  - Bash(.venv/bin/ubdemo log *)
  - Bash(.venv/bin/ubdemo check *)
  - Bash(.venv/bin/ubdemo init *)
  - Bash(mise run ubdemo-check-*)
  - Bash(mise run ubdemo-repair-blog-ids*)
  - Bash(mise run ubdemo-update-subgroup*)
  - Bash(mise run ubdemo-list-*)
---

# 写任意一篇博文

先头脑风暴、再落稿的通用写作流程。**判据全在 `ubdemo-blog-standard` 里，本文只讲怎么走流程。**

前置加载 `/ubdemo-blog-standard` 和 `/ubdemo-cli`，然后读：

- [02-document-contract.md](../ubdemo-blog-standard/references/02-document-contract.md)
- [03-heading.md](../ubdemo-blog-standard/references/03-heading.md)
- [04-writing-style.md](../ubdemo-blog-standard/references/04-writing-style.md)
- [01-repository-layout.md](../ubdemo-blog-standard/references/01-repository-layout.md)：定目录名和位置时用
- 动 mermaid 时读 [05-mermaid.md](../ubdemo-blog-standard/references/05-mermaid.md)，加图片或附页时读 [06-assets.md](../ubdemo-blog-standard/references/06-assets.md)

目标：`$ARGUMENTS`。没给主题就先问用户想写什么，不要猜。

## 边界

- 已有 `_plan.md` 的系列里按规划写下一篇，用 `/ubdemo-write`，它会回写规划状态。本 skill 面向没有规划的单篇，或者还在找角度的篇。
- 成系列但还没规划，先建议跑 `/ubdemo-plan`。
- 从 `/ubdemo-sg-<subgroup>` 进来时，跳过第 1 步，第 2 步换成全量读取那个 subgroup 目录，见 [08-subgroup-writer.md](../ubdemo-blog-standard/references/08-subgroup-writer.md)。

## 流程

### 1. 定分类

```bash
.venv/bin/ubdemo list subgroups
```

把分类列表给用户，结合主题给出建议，问这篇放哪个 `<group>/<subgroup>`。都不合适就建议一个新的 `<group>/<subgroup>`，等用户确认。新 subgroup 用 `.venv/bin/ubdemo init subgroup blogs/<group>/<subgroup>` 建（group 还不存在时先 `init group`），然后补上 H1、主题和介绍。

### 2. 取已有博文作上下文

```bash
.venv/bin/ubdemo list blogs
```

按标题自主挑 3 到 5 篇最相关的，用 Read 读 README.md。同一 subgroup 的优先，标题关键词重叠的次之。目的是避免重复、对齐术语、找差异化角度，不用通读。目标 subgroup 有 `_plan.md` 的也读一下。

### 3. 头脑风暴

基于上下文跟用户讨论，用选择题（AskUserQuestion）收敛：

- 这篇与已有博文的**差异化角度**
- 目标读者与水位
- 核心观点
- H2 骨架

每个选项写成能直接执行的具体方案，把你的判断放第一个并标 `(推荐)`。**等用户确认或调整后再动笔。**

### 4. 落稿

写到 `blogs/<group>/<subgroup>/<NN>-<slug>/README.md`，序号按现有最大序号顺延，slug 是 H1 的英文 slug。新博文直接写进 `blogs/`。

照 reference 做，这里只重申最容易漏的：

- `blog_id:` 留空，本文链接写 `[LINK_PLACE_HOLDER](LINK_PLACE_HOLDER)`。
- 作者默认 `UbdemoAuthor`，更新时间填今天。
- H2 编号、之间用 `---` 分隔，没有 H4。
- 默认不手写指向其他博文的链接（建议，不是硬规则；用户要加就加）。

### 5. 检查

```bash
.venv/bin/ubdemo log blogs/<group>/<subgroup>/<NN>-<slug>/README.md
mise run ubdemo-check-mermaid blogs/<group>/<subgroup>/<NN>-<slug>
```

除了 `blog_id`（MISSING）和 `本文链接`（INVALID，占位符）这两个新文件的正常状态，其他字段都要 VALID。mermaid 校验退出码必须为 0。然后过一遍 [11-checklist.md](../ubdemo-blog-standard/references/11-checklist.md)，不符合的主动改。

### 6. 分配 blog_id 并更新索引

问用户要不要现在分配 `blog_id` 并把这篇加进 `## 文章目录`。用户同意后跑（两条都只改本地文件，顺序不能反）：

```bash
mise run ubdemo-repair-blog-ids-real-run
mise run ubdemo-update-subgroup-real-run
mise run ubdemo-check-all
```

跑之前可以先跑不带 `-real-run` 的 dry-run 给用户看会改哪些文件。如果目标 subgroup 有 `_plan.md`，把这篇登记进篇目总览表。

## 不做的事

- 不动其他篇。
- 不跑 build 和任何发布到 R2 的命令。要发布，交给 `/ubdemo-cloud-maintain`。

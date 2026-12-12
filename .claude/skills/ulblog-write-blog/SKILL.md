---
name: ulblog-write-blog
description: "写任意一篇博文的通用助手：先用 ulblog list 读已有博文拿上下文，与用户头脑风暴定角度和结构，再按 ulblog-base 落稿、校验、更新索引。当用户要写一篇讲 xxx 的博客、想先聊聊选题再写时使用。触发词例如「写一篇博客」「我想写一篇讲 xxx 的」「帮我头脑风暴一篇新博文」。"
argument-hint: "[主题描述, 或 <group>/<subgroup>]"
allowed-tools:
  - Read
  - Write
  - Edit
  - Glob
  - Grep
  - AskUserQuestion
  - Skill
  - Bash(.venv/bin/ulblog list *)
  - Bash(.venv/bin/ulblog log *)
  - Bash(.venv/bin/ulblog check *)
  - Bash(.venv/bin/ulblog init *)
  - Bash(mise run ulblog-check-*)
  - Bash(.venv/bin/ulblog repair-blog-ids*)
  - Bash(mise exec -- .venv/bin/ulblog update-subgroup*)
  - Bash(mise run ulblog-list-*)
---

# 写任意一篇博文

先头脑风暴、再落稿的通用写作流程。**判据全在 `ulblog-base` 里，本文只讲怎么走流程。**

先读 [../ulblog-base/SKILL.md](../ulblog-base/SKILL.md)，然后读：

- [../ulblog-base/references/02-repository-layout.md](../ulblog-base/references/02-repository-layout.md)：定目录名和位置时用
- [../ulblog-base/references/03-document-contract.md](../ulblog-base/references/03-document-contract.md)
- [../ulblog-base/references/04-heading.md](../ulblog-base/references/04-heading.md)
- [../ulblog-base/references/07-writing-style.md](../ulblog-base/references/07-writing-style.md)
- [../ulblog-base/references/08-checklist.md](../ulblog-base/references/08-checklist.md)：收工时用

视情况再读：加图片或附页时读 [../ulblog-base/references/05-assets.md](../ulblog-base/references/05-assets.md)，动 mermaid 时读 [../ulblog-base/references/06-mermaid.md](../ulblog-base/references/06-mermaid.md)，从 `/ulblog-sg-<subgroup>` 进来时读 [../ulblog-base/references/10-subgroup-writer.md](../ulblog-base/references/10-subgroup-writer.md)。

目标：`$ARGUMENTS`。没给主题就先问用户想写什么，不要猜。

## 边界

- 已有 `_plan.md` 的系列里按规划写下一篇，用 `/ulblog-write`，它会回写规划状态。本 skill 面向没有规划的单篇，或者还在找角度的篇。
- 成系列但还没规划，先建议跑 `/ulblog-plan`。
- 从 `/ulblog-sg-<subgroup>` 进来时，跳过第 1 步，第 2 步换成全量读取那个 subgroup 目录，见 `10-subgroup-writer` 第 3 节。

## 流程

### 1. 定分类

```bash
.venv/bin/ulblog list subgroups
```

把分类列表给用户，结合主题给出建议，问这篇放哪个 `<group>/<subgroup>`。都不合适就建议一个新的 `<group>/<subgroup>`，等用户确认。新 subgroup 用 `.venv/bin/ulblog init subgroup blogs/<group>/<subgroup>` 建（group 还不存在时先 `init group`），然后补上 H1、front matter 的 `description` 和系列介绍（也可以建的时候直接带 `--description="..."`）。

### 2. 取已有博文作上下文

```bash
.venv/bin/ulblog list blogs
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

写到 `blogs/<group>/<subgroup>/<NN>-<slug>/README.md`，序号按现有最大序号顺延，slug 是 H1 的英文 slug。新博文直接写进 `blogs/`。推荐先用 init 生成文件头，再改 H1、写正文：

```bash
.venv/bin/ulblog init blog blogs/<group>/<subgroup>/<NN>-<slug> --description="一两句话: 这篇讲什么."
```

照 reference 做，这里只重申最容易漏的：

- front matter 按 `blog_id`、`description`、`author`、`created_at`、`updated_at` 的顺序写。init 会生成 `blog_id`、两个日期填今天、`author` 默认 `UbdemoAuthor`；手写时 `blog_id:` 留空。
- `description` 一到两句话，加双引号，不能是 `""`。
- H1 下面直接是正文。不要手写作者、日期、本文链接，也不要手写 AI 伴读链接，页面头部和 AI 伴读由构建生成。
- 实质改动一篇已有博文的正文时，把 `updated_at` 改成今天，`created_at` 不动。
- H2 编号、之间用 `---` 分隔，没有 H4。
- 默认不手写指向其他博文的链接（建议，不是硬规则；用户要加就加）。

### 5. 检查

```bash
.venv/bin/ulblog log blogs/<group>/<subgroup>/<NN>-<slug>/README.md
mise run ulblog-check-mermaid blogs/<group>/<subgroup>/<NN>-<slug>
```

所有字段都要 VALID。唯一的例外是手写新文件时留空的 `blog_id`（MISSING），repair 后就好；用 init 建的文件连它也是 VALID。mermaid 校验退出码必须为 0。然后过一遍 `08-checklist`，不符合的主动改。

### 6. 分配 blog_id 并更新索引

问用户要不要现在把这篇加进 `## 文章目录`（`blog_id` 还空着的话顺便分配）。这几步只改本地文件，agent 可以跑；先问一句是本 skill 的习惯。用户同意后跑（顺序不能反）：

```bash
.venv/bin/ulblog repair-blog-ids --real-run
mise exec -- .venv/bin/ulblog update-subgroup --real-run
mise run ulblog-check-all
```

跑之前可以先跑不带 `--real-run` 的 dry-run 给用户看会改哪些文件。repair 报 INVALID 或重复的 `blog_id`（退出码 2）时什么都没写：把坏值列给用户，由用户改回原值，不要换新 id。如果目标 subgroup 有 `_plan.md`，把这篇登记进篇目总览表。

## 不做的事

- 不动其他篇。
- 不跑构建和任何发布到 R2 的命令，本 skill 只管写。要构建或发布，交给 `/ulblog-cloud-maintain`。

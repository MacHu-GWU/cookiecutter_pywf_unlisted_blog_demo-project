---
name: ulblog-write
description: "写系列里的一篇博文。默认从 subgroup 的 _plan.md 里挑一篇按规划写并回写状态，也支持写没有规划的独立单篇。当用户要续写系列里的下一篇、写指定序号的一篇、或重写某一篇时使用。触发词例如「写下一篇」「把 05 写了」「按规划写这个系列」。"
argument-hint: "[<group>/<subgroup>，或篇目序号，或主题]"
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
---

# 写系列里的一篇

先读 [../ulblog-base/SKILL.md](../ulblog-base/SKILL.md)，写之前必读：

- [../ulblog-base/references/09-series-plan.md](../ulblog-base/references/09-series-plan.md)：`_plan.md` 的结构（本 skill 按位置读它）、系列类型与读者水位。
- [../ulblog-base/references/03-document-contract.md](../ulblog-base/references/03-document-contract.md)
- [../ulblog-base/references/04-heading.md](../ulblog-base/references/04-heading.md)
- [../ulblog-base/references/07-writing-style.md](../ulblog-base/references/07-writing-style.md)
- [../ulblog-base/references/08-checklist.md](../ulblog-base/references/08-checklist.md)：收工时用。

视情况再读：加图片、代码附件或附页时读 [../ulblog-base/references/05-assets.md](../ulblog-base/references/05-assets.md)，写或改 mermaid 块时读 [../ulblog-base/references/06-mermaid.md](../ulblog-base/references/06-mermaid.md)。

**本文只讲流程，判据全在那几份 reference 里。**

目标：`$ARGUMENTS`。

---

## 1. 定位要写哪一篇

看目标 subgroup 有没有 `_plan.md`：

**有规划（默认路径）。** 读 `_plan.md`，看篇目总览表的状态列。用户指定了篇号就写那篇；没指定就挑第一个 `待写` 的，写之前跟用户确认一句。

**没有规划。**

- 彼此无关的独立单篇：走 `/ulblog-write-blog`，它带头脑风暴。
- 成系列但还没规划：**停下来建议用户先跑 `/ulblog-plan`**。没有规划就写系列，写到第四五篇一定会发现前面几篇的水位和术语对不上。

---

## 2. 装弹

写之前把这四样读进来：

1. **`_plan.md` 的 H2 #1**：读者水位、系列类型、排序判据。
2. **`_plan.md` 里这一篇的 H3**：核心观点、description、讲述顺序。
3. **`_plan.md` 的 H2 #4**：术语表和刻意偏离。术语照表用，不要自己起名。
4. **相邻已写的一到两篇**：保持格式同构和衔接。递进型系列必读上一篇的结尾，那是你要接的棒。

---

## 3. 写

落到 `blogs/<group>/<subgroup>/<NN>-<slug>/README.md`。序号和 slug 用 `_plan.md` 总览表里定好的，不要临时另起。新博文直接写进 `blogs/`。

新篇推荐先用 init 生成文件头，`description` 直接抄 `_plan.md` 里这一篇那句：

```bash
.venv/bin/ulblog init blog blogs/<group>/<subgroup>/<NN>-<slug> --description="<_plan.md 里的 description>"
```

照 reference 做，这里只重申最容易漏的：

- front matter 按 `blog_id`、`description`、`author`、`created_at`、`updated_at` 的顺序写。init 会生成 `blog_id`、两个日期填今天、`author` 默认 `UbdemoAuthor`；手写时 `blog_id:` 留空。
- `description` 抄 `_plan.md` 里那句，改动了就回写规划文件。
- **重写已有的一篇**：正文有实质改动就把 `updated_at` 改成今天，`created_at` 和 `blog_id` 不动。
- H1 下面直接是正文。不要手写作者、日期、本文链接、AI 伴读链接，页面头部和 AI 伴读由构建生成。
- 承上启下只有递进型系列才做，罗列型不要硬加。判据见 `09-series-plan` 5.1。
- 默认不手写跨篇链接（建议，不是硬规则），见 `07-writing-style` 第 6 节。

**「讲述顺序」是逻辑不是骨架**，H2 怎么切由你写的时候定。

---

## 4. 检查

```bash
.venv/bin/ulblog log blogs/<group>/<subgroup>/<NN>-<slug>/README.md
mise run ulblog-check-mermaid blogs/<group>/<subgroup>/<NN>-<slug>
```

字段全部 VALID（手写新文件时留空的 `blog_id` 为 MISSING 是唯一例外，repair 后就好）；mermaid 校验退出码必须是 0。然后逐项过 `08-checklist`，不符合的主动改。

---

## 5. 收尾

**回写 `_plan.md`**：把这一篇的状态从 `待写` 改成 `已写`。下次靠它挑篇目。

写的过程中发现规划有问题（顺序不对、两篇重了、缺一篇），**记在 `_plan.md` 的「待办」里，不要临时改规划**，攒到统稿时一起处理。

索引页可以现在更新，也可以攒到统稿。这两步只改本地文件，agent 可以跑；本 skill 的习惯是先问用户一句要不要现在更新（顺序不能反）：

```bash
.venv/bin/ulblog repair-blog-ids --real-run && mise exec -- .venv/bin/ulblog update-subgroup --real-run
```

## 不做的事

- 不动其他篇。发现别篇有问题记进待办，那是 `/ulblog-revise` 的活。
- 不重排篇目。那是 `/ulblog-plan` 的活。
- 不跑构建和任何发布到 R2 的命令，本 skill 只管写。要构建或发布，交给 `/ulblog-cloud-maintain`。

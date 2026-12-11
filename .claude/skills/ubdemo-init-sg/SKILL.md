---
name: ubdemo-init-sg
description: "为指定的博客 subgroup 目录生成极简的 /ubdemo-sg-<subgroup> 上下文指针 skill（写到 .claude/skills/ubdemo-sg-<subgroup>/SKILL.md）。生成的 skill 只负责加载 /ubdemo-blog-standard 与 /ubdemo-write-blog 并把上下文锁定到该 subgroup 目录，不含任何具体业务内容。当用户调用 /ubdemo-init-sg <subgroup路径或名字> 或说「给这个 subgroup 建个专属 skill」时使用。"
argument-hint: "<blogs/<group>/<subgroup> 或 <group>/<subgroup> 或 <subgroup>>"
allowed-tools:
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Bash(.venv/bin/ubdemo list *)
  - Bash(.venv/bin/ubdemo init *)
---

# 生成 subgroup 专属写作指针

接收一个 subgroup 目录路径或名称，在 `.claude/skills/ubdemo-sg-<subgroup>/SKILL.md` 生成零业务内容的指针 skill。只生成这一个文件，不做别的目录镜像。

前置加载 `/ubdemo-blog-standard`，并读：

- [08-subgroup-writer.md](../ubdemo-blog-standard/references/08-subgroup-writer.md)：**必读**，上下文契约与纯目录指针原则
- [01-repository-layout.md](../ubdemo-blog-standard/references/01-repository-layout.md)：确认 `blogs/<group>/<subgroup>` 结构与命名

目标：`$ARGUMENTS`。没给参数就先跑 `.venv/bin/ubdemo list subgroups` 列出可用 subgroup 让用户选，不要猜。

---

## 流程

### 1. 解析并校验目标路径

接受以下任意形式：

- 路径：`/abs/path/.../blogs/<group>/<subgroup>`、`blogs/<group>/<subgroup>`、`<group>/<subgroup>`
- 仅 subgroup 名：`<subgroup>`（用 `Glob` 搜 `blogs/*/<subgroup>`，或看 `.venv/bin/ubdemo list subgroups`）

校验：

1. 归一化为仓库相对路径 `blogs/<group>/<subgroup>`，提取 `<group>` 与 `<subgroup>`。
2. 匹配到多个同名 `<subgroup>`，用 `AskUserQuestion` 让用户选。
3. 目录不存在，用 `AskUserQuestion` 确认是否新建；确认后跑 `.venv/bin/ubdemo init subgroup blogs/<group>/<subgroup> --description="<一两句话: 这个系列讲什么>"`（group 不存在时先 `init group`；用户还说不清系列讲什么就不带 `--description`，提醒他之后补上 `description`，否则 `check` 会报）。
4. `.claude/skills/ubdemo-sg-<subgroup>/` 已存在，先读它，问用户是否覆盖。不同 group 下有同名 subgroup 时，skill 名改用 `ubdemo-sg-<group>-<subgroup>` 以免冲突，并告诉用户。

### 2. 生成 `/ubdemo-sg-<subgroup>`

遵循纯目录指针原则，**不写入任何与该系列具体内容、篇目或业务相关的描述**。写入 `.claude/skills/ubdemo-sg-<subgroup>/SKILL.md`，把 `<group>`、`<subgroup>` 替换成实际值：

````markdown
---
name: ubdemo-sg-<subgroup>
description: "在 blogs/<group>/<subgroup> 系列上下文中撰写或修改博文。自动加载 /ubdemo-blog-standard 与 /ubdemo-write-blog，并将该 subgroup 下的规划文件与全部已有博文纳入上下文。"
argument-hint: "[本篇主题、序号或写作要求]"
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
---

# Subgroup 系列写作上下文：`blogs/<group>/<subgroup>`

**前置加载 `/ubdemo-blog-standard` 和 `/ubdemo-write-blog`。本文只将工作目录锁定为 `blogs/<group>/<subgroup>`，不含任何系列业务内容。**

必读：

- [../ubdemo-write-blog/SKILL.md](../ubdemo-write-blog/SKILL.md)：写作主流程（跳过「1. 定分类」；把「2. 取已有博文作上下文」换成全量读取本 subgroup 目录）
- [../ubdemo-blog-standard/references/08-subgroup-writer.md](../ubdemo-blog-standard/references/08-subgroup-writer.md)：本目录的上下文加载契约（读 `_plan.md`、`README.md` 与同系列全部已有博文）

**固定上下文目录**：`blogs/<group>/<subgroup>`

目标：`$ARGUMENTS`。
````

### 3. 汇报

告诉用户创建（或更新）的文件路径，并提示：之后直接输入 `/ubdemo-sg-<subgroup> [主题或要求]`，就会加载规范、写作流程和 `blogs/<group>/<subgroup>` 的全量上下文。新 skill 可能要新开一个会话才会出现在列表里。

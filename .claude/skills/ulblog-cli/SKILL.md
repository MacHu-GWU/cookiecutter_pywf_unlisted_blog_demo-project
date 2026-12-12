---
name: ulblog-cli
description: "ulblog CLI 与 ulblog-* mise 任务的用法：列出博客结构、校验 README、看单个文件的字段状态、初始化 README、补 blog_id、重算文章目录、本地构建、部署和清理孤儿的 dry-run，以及查某个命令的 flag、JSON 字段和退出码。当用户问某个 ulblog 命令怎么用、或要跑单个只读或本地命令时使用。"
allowed-tools:
  - Read
  - Bash(mise run ulblog-list-*)
  - Bash(mise run ulblog-stats)
  - Bash(mise run ulblog-check-*)
  - Bash(mise run ulblog-build)
  - Bash(mise run ulblog-build-real-run)
  - Bash(mise run ulblog-deploy)
  - Bash(mise run ulblog-delete-orphans)
  - Bash(.venv/bin/ulblog list *)
  - Bash(.venv/bin/ulblog check *)
  - Bash(.venv/bin/ulblog log *)
  - Bash(.venv/bin/ulblog init *)
  - Bash(.venv/bin/ulblog new-blog-id*)
  - Bash(.venv/bin/ulblog new-search-slug)
  - Bash(.venv/bin/ulblog is-valid-blog-id *)
  - Bash(mise exec -- .venv/bin/ulblog build-blog-url *)
  - Bash(.venv/bin/ulblog repair-blog-ids*)
  - Bash(mise exec -- .venv/bin/ulblog update-subgroup*)
  - Bash(mise exec -- .venv/bin/ulblog build --*)
---

# ulblog CLI 与 mise 任务

帮用户查和跑 `ulblog` 命令。本 skill 只放最常用的几条，完整参考在 base 里。

先读 [../ulblog-base/SKILL.md](../ulblog-base/SKILL.md)，然后：

- [../ulblog-base/references/14-cli-reference.md](../ulblog-base/references/14-cli-reference.md)：每个命令、flag、JSON 字段、退出码，哪些碰 R2。
- [../ulblog-base/references/01-pipeline.md](../ulblog-base/references/01-pipeline.md)：命令在流水线里的位置、构建清单的拒绝条件、agent 能跑什么、配置从哪来。

## 最常用的命令

```bash
mise run ulblog-list-blogs                     # 全部 group / subgroup / blog
mise run ulblog-check-all                      # 三级 README 校验
mise run ulblog-check-mermaid [路径]           # mermaid 语法
.venv/bin/ulblog log <README 路径>             # 一份 README 每个字段的状态
mise run ulblog-build                          # 构建 dry-run
mise run ulblog-build-real-run                 # repair → update-subgroup → check-all → build（只改本地）
mise run ulblog-deploy                         # 部署 dry-run（读 R2，要凭证）
mise exec -- .venv/bin/ulblog build-blog-url <blog_id>   # 一个 blog_id 的公开链接
```

## 边界

- 写 R2 的 real-run（`mise run ulblog-deploy-real-run`、`mise run ulblog-all-real-run`、`mise run ulblog-delete-orphans-real-run`，CLI 的 `publish --real-run`、`delete-orphans --real-run`）本 skill 不跑，也没有权限跑：跑对应的 dry-run，把 real-run 命令打印给用户。要带用户走完整个发布流程，用 `/ulblog-cloud-maintain`。
- 退出码 2 是安全保险在拒绝，按报错提示修好再重试，不要绕过。
- 不要打印凭证和搜索页 slug 的值，不读 `$HOME/home_secret.toml` 和 `mise.local.toml`。`new-search-slug` 的输出只交给用户。

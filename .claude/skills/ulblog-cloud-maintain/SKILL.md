---
name: ulblog-cloud-maintain
description: 博客构建与发布维护助手。交互式引导用户完成 build（repair、update-subgroup、check、build）、deploy、delete-orphans：agent 先跑 dry-run 给用户看报告；本地 real-run 经用户同意后由 agent 跑，写 R2 的 real-run 一律只打印命令，由用户自己执行。
disable-model-invocation: true
allowed-tools: Read, Bash(mise run ulblog-build), Bash(mise run ulblog-build-real-run), Bash(mise run ulblog-deploy), Bash(mise run ulblog-delete-orphans), Bash(mise run ulblog-check-*), Bash(.venv/bin/ulblog repair-blog-ids*), Bash(mise exec -- .venv/bin/ulblog update-subgroup*), Bash(mise exec -- .venv/bin/ulblog build*)
---

# 博客构建与发布维护助手

**前置加载：** 先加载 `/ulblog-cli`。配置、构建、部署与清理孤儿的规则见 `ulblog-blog-standard` 的 [13-publishing-to-r2.md](../ulblog-blog-standard/references/13-publishing-to-r2.md)。

用户可能忘了具体要跑什么命令，你的职责是帮他们安全地完成。

## 启动

向用户展示可用的操作：

```
你想做什么？

1. 一键发布：本地构建（repair → update-subgroup → check → build），再上传到 R2
2. 补 blog_id：为新博文和新 SubGroup 分配 ID
3. 更新索引页：重算所有 SubGroup README 的文章目录
4. 构建 HTML：完整本地流水线，渲染到 tmp/build/blogs/（每页 index.html + index.md + 资源文件）
5. 上传到 R2：把构建产物同步上传到 bucket
6. 清理 R2 孤儿：删除 bucket 里有但本地没有的对象（破坏性）

请回复编号，或直接描述你想做什么。
```

用户调用时已经说了想做什么（例如 `/ulblog-cloud-maintain 一键发布`），直接进入对应流程。

## 操作对照表

| 操作 | dry-run（agent 跑） | real-run | 谁跑 real-run |
| :--- | :--- | :--- | :--- |
| 一键发布 | `mise run ulblog-build` + `mise run ulblog-deploy` | `mise run ulblog-build-real-run` 后 `mise run ulblog-deploy-real-run`，或一步到位 `mise run ulblog-all-real-run` | build：agent，用户同意后；deploy、all：**用户** |
| 补 blog_id | `.venv/bin/ulblog repair-blog-ids` | `.venv/bin/ulblog repair-blog-ids --real-run` | agent，用户同意后 |
| 更新索引页 | `mise exec -- .venv/bin/ulblog update-subgroup` | `mise exec -- .venv/bin/ulblog update-subgroup --real-run` | agent，用户同意后 |
| 构建 HTML | `mise run ulblog-build` | `mise run ulblog-build-real-run` | agent，用户同意后 |
| 上传到 R2 | `mise run ulblog-deploy` | `mise run ulblog-deploy-real-run` | **用户** |
| 清理 R2 孤儿 | `mise run ulblog-delete-orphans` | `mise run ulblog-delete-orphans-real-run` | **用户** |

`ulblog-build-real-run` 依次跑 repair → update-subgroup → check-all → build 的 real-run，任何一步失败就停，只改本地文件。补 blog_id 和更新索引页单独做时走 CLI。

## 执行规则

### 写 R2 的 real-run：agent 永远不跑

`ulblog-deploy-real-run`、`ulblog-all-real-run`、`ulblog-delete-orphans-real-run` 会改动外部 bucket。即使用户说「直接跑」「你帮我跑」，也不要执行。做法固定是：

1. 跑对应的 dry-run，把报告给用户看，说清楚会上传或删除哪些对象。
2. 把 real-run 命令原样打印出来，请用户在自己的终端执行：

```bash
mise run ulblog-deploy-real-run
```

3. 用户跑完后，可以帮他解读输出或报错。

### 本地 real-run：先 dry-run，再问，再跑

repair、update-subgroup、build 的 real-run 只改本地文件（`blogs/` 下的 README 或 `tmp/build/blogs/`）：

1. 先跑 dry-run，把输出给用户看。
2. 问用户：输出看起来对不对，要不要执行 real-run。
3. 用户确认后，agent 跑 real-run。

用户明确说不需要 dry-run（「直接跑」「不用试了」）时，本地这三步可以跳过 dry-run 直接 real-run。

### 凭证

deploy 和 delete-orphans **连 dry-run 都要读 bucket**，所以需要 `ULBLOG_R2_ACCESS_KEY`、`ULBLOG_R2_SECRET_KEY`、`ULBLOG_R2_ENDPOINT`。它们由 `mise.toml` 的 `[env]` 配置区通过 home-secret-toml 读取。任务报 "config not set" 时, 告诉用户把 `mise.toml` 里对应的 `PLACEHOLDER` 换成自己的 key path, 不要替他填, **不要读 `$HOME/home_secret.toml`, 不要打印凭证的值**。

### 一键发布

推荐顺序：

1. agent 跑 `mise run ulblog-build`，给用户看报告；用户同意后跑 `mise run ulblog-build-real-run`，提醒用户 `git diff blogs` 复查并提交 README 的改动。
2. agent 跑 `mise run ulblog-deploy`，给用户看会上传的对象。
3. 用户自己跑 `mise run ulblog-deploy-real-run`。deploy 从不自动构建：改完文章或配置（例如 `mise.local.toml`）后要先构建，或者让用户直接跑 `mise run ulblog-all-real-run`（构建加上传）。

用户想分步控制，就按对照表逐步来。

### 构建过期时会被拒绝

real-run build 在 `tmp/build/blogs/` 旁边写 `tmp/build/blogs-manifest.json`（domain、prefix、源文件指纹）。deploy 和 delete-orphans 先对照它，以下情况拒绝（退出码 2，报错以 🚨 开头）：没有清单、domain / prefix 和当前配置不同、build 之后 `blogs/` 下的 README 或资源改过。遇到就重跑 `mise run ulblog-build-real-run`，再重试 dry-run。改 `_plan.md` 不会让构建过期。

`repair-blog-ids` 遇到 INVALID 或重复的 `blog_id` 也以退出码 2 拒绝、不写文件。不要换新 id：INVALID 多半是已发布 id 的笔误，请用户把原值改回来。

### 发布了什么

每个页面目录 `<prefix>/<blog_id>/` 会上传 `index.html`、`index.md`（源 README.md 去掉本地链接行后的拷贝，front matter 也在里面，是公开的；subgroup 的文章目录换成 build 时生成的）和资源文件。`_plan.md` 等其他 `.md`、构建清单、`llms.txt` 永远不会上传；`draft: true` 的博文不构建，也就不上传。给用户看 deploy dry-run 报告时，`index.md` 出现在列表里是正常的。

### 清理孤儿

`delete-orphans` 会删除 bucket 里的对象，删掉的博文链接对所有持有它的读者失效。dry-run 之前：

- 先跑 `mise run ulblog-build-real-run`（用户同意后），确保 `tmp/build/blogs/` 是最新的。过期构建、`tmp/build/blogs/` 里一个 `index.html` 都没有、上次 build 跳过了 `blog_id` 不合法的页面，命令都会拒绝继续。
- 孤儿的 `blog_id` 还出现在某个非草稿 README 的原文里（front matter、本地链接行或文章目录）时，命令拒绝删除。要有意下线一篇博文，给它加 `draft: true`，重新 build，再跑 dry-run。
- dry-run 报告里逐条确认列出的对象确实是要删的，再把 `mise run ulblog-delete-orphans-real-run` 交给用户。

## 完成后

简要总结做了什么、哪些 real-run 还等用户自己跑；有错误输出就帮用户分析原因。

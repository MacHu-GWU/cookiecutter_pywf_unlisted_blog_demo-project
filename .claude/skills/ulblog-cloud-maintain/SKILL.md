---
name: ulblog-cloud-maintain
description: 博客构建与发布维护助手。交互式引导用户完成 repair、update-subgroup、build、publish、delete-orphans：agent 先跑 dry-run 给用户看报告；本地 real-run 经用户同意后由 agent 跑，写 R2 的 real-run 一律只打印命令，由用户自己执行。
disable-model-invocation: true
allowed-tools: Read, Bash(mise run ulblog-all), Bash(mise run ulblog-repair-blog-ids*), Bash(mise run ulblog-update-subgroup*), Bash(mise run ulblog-build*), Bash(mise run ulblog-publish), Bash(mise run ulblog-delete-orphans), Bash(mise run ulblog-check-*), Bash(mise run ulblog-migrate-metadata*)
---

# 博客构建与发布维护助手

**前置加载：** 先加载 `/ulblog-cli`。用户文档见 `docs/source/03-Publishing-To-R2/index.rst`。

用户可能忘了具体要跑什么命令，你的职责是帮他们安全地完成。

## 启动

向用户展示可用的操作：

```
你想做什么？

1. 一键发布：repair → update-subgroup → build → publish 全流程
2. 补 blog_id：为新博文和新 SubGroup 分配 ID
3. 更新索引页：重算所有 SubGroup 的文章目录
4. 构建 HTML：把 markdown 渲染到 tmp/blogs/（每页 index.html + index.md + 资源文件）
5. 上传到 R2：把构建产物同步上传到 bucket
6. 清理 R2 孤儿：删除 bucket 里有但本地没有的对象（破坏性）

请回复编号，或直接描述你想做什么。
```

用户调用时已经说了想做什么（例如 `/ulblog-cloud-maintain 一键发布`），直接进入对应流程。

## 操作对照表

| 操作 | dry-run（agent 跑） | real-run | 谁跑 real-run |
| :--- | :--- | :--- | :--- |
| 一键发布 | `mise run ulblog-all` | `mise run ulblog-all-real-run` | **用户** |
| 补 blog_id | `mise run ulblog-repair-blog-ids` | `mise run ulblog-repair-blog-ids-real-run` | agent，用户同意后 |
| 更新索引页 | `mise run ulblog-update-subgroup` | `mise run ulblog-update-subgroup-real-run` | agent，用户同意后 |
| 构建 HTML | `mise run ulblog-build` | `mise run ulblog-build-real-run` | agent，用户同意后 |
| 上传到 R2 | `mise run ulblog-publish` | `mise run ulblog-publish-real-run` | **用户** |
| 清理 R2 孤儿 | `mise run ulblog-delete-orphans` | `mise run ulblog-delete-orphans-real-run` | **用户** |

`mise run ulblog-deploy-real-run`（repair + update-subgroup 的 real-run，再跑 `ulblog-all-real-run`）同样写 R2，也只由用户跑。

## 执行规则

### 写 R2 的 real-run：agent 永远不跑

`ulblog-publish-real-run`、`ulblog-all-real-run`、`ulblog-delete-orphans-real-run`、`ulblog-deploy-real-run` 会改动外部 bucket。即使用户说「直接跑」「你帮我跑」，也不要执行。做法固定是：

1. 跑对应的 dry-run，把报告给用户看，说清楚会上传或删除哪些对象。
2. 把 real-run 命令原样打印出来，请用户在自己的终端执行：

```bash
mise run ulblog-publish-real-run
```

3. 用户跑完后，可以帮他解读输出或报错。

### 本地 real-run：先 dry-run，再问，再跑

repair、update-subgroup、build 的 real-run 只改本地文件（`blogs/` 下的 README 或 `tmp/blogs/`）：

1. 先跑 dry-run，把输出给用户看。
2. 问用户：输出看起来对不对，要不要执行 real-run。
3. 用户确认后，agent 跑 real-run。

用户明确说不需要 dry-run（「直接跑」「不用试了」）时，本地这三步可以跳过 dry-run 直接 real-run。

### 凭证

publish 和 delete-orphans **连 dry-run 都要读 bucket**，所以需要 `ULBLOG_R2_ACCESS_KEY`、`ULBLOG_R2_SECRET_KEY`、`ULBLOG_R2_ENDPOINT`。它们由 `mise.toml` 的 `[env]` 配置区通过 home-secret-toml 读取。任务报 "config not set" 时, 告诉用户把 `mise.toml` 里对应的 `PLACEHOLDER` 换成自己的 key path, 不要替他填, **不要读 `$HOME/home_secret.toml`, 不要打印凭证的值**。

### 一键发布

`ulblog-all` 内部串行跑 repair → update-subgroup → build → publish 四步的 dry-run。推荐顺序：

1. agent 跑 `mise run ulblog-repair-blog-ids-real-run` 和 `mise run ulblog-update-subgroup-real-run`（用户同意后），提醒用户 `git diff blogs` 复查并提交。
2. agent 跑 `mise run ulblog-all`，给用户看报告。
3. 用户自己跑 `mise run ulblog-all-real-run`。

用户想分步控制，就按对照表逐步来。

开始之前如果 `mise run ulblog-check-all` 报大量 front matter 字段 MISSING，多半是还有旧格式（H1 下 blockquote）的 README：先跑 `mise run ulblog-migrate-metadata` 看列表，经用户同意再跑 `mise run ulblog-migrate-metadata-real-run`（只改本地文件），见 `/ulblog-cli`。

### 发布了什么

每个页面目录 `<prefix>/<blog_id>/` 会上传 `index.html`、`index.md`（源 README.md 去掉本地链接行后的拷贝，front matter 也在里面，是公开的）和资源文件。`_plan.md` 等其他 `.md` 永远不会上传。给用户看 publish dry-run 报告时，`index.md` 出现在列表里是正常的。

### 清理孤儿

`delete-orphans` 会删除 bucket 里的对象，删掉的博文链接对所有持有它的读者失效。dry-run 之前：

- 先跑 `mise run ulblog-build-real-run`（用户同意后），确保 `tmp/blogs/` 是最新的。`tmp/blogs/` 里一个 `index.html` 都没有时，命令会拒绝继续。
- dry-run 报告里逐条确认列出的对象确实是要删的，再把 `mise run ulblog-delete-orphans-real-run` 交给用户。

## 完成后

简要总结做了什么、哪些 real-run 还等用户自己跑；有错误输出就帮用户分析原因。

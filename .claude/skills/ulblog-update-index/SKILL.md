---
name: ulblog-update-index
description: "批量为缺 blog_id 的博文与 SubGroup 分配 blog_id，再按 blog_id 重算所有 SubGroup 索引页的文章目录链接，最后校验；需要时再跑本地 build 刷新本地链接行。只改本地文件。当用户要补 blog_id、刷新文章目录、或改了域名和 prefix 之后更新索引时使用。"
allowed-tools: Read, Bash(.venv/bin/ulblog repair-blog-ids*), Bash(mise exec -- .venv/bin/ulblog update-subgroup*), Bash(mise run ulblog-check-*), Bash(mise run ulblog-build-real-run)
---

# 批量更新索引页

先读 [../ulblog-base/SKILL.md](../ulblog-base/SKILL.md)，然后：

- [../ulblog-base/references/01-pipeline.md](../ulblog-base/references/01-pipeline.md)：这几步在流水线里的位置（第 3 节）、agent 能跑什么（第 7 节）。
- [../ulblog-base/references/03-document-contract.md](../ulblog-base/references/03-document-contract.md)：字段契约，校验报的问题按它手改。
- 要查命令的 flag 或 JSON 字段时，读 [../ulblog-base/references/14-cli-reference.md](../ulblog-base/references/14-cli-reference.md)。

下面的 real-run 只改本地文件、不碰 R2，agent 可以直接跑（base 的规则），所以本 skill 不再逐步确认。这里用 CLI 单步而不是 `ulblog-build-real-run`：后者在 check 失败时会停在 build 之前，单步跑能把每一步的结果分开汇报。

## 步骤

### 1. 补 blog_id

```bash
.venv/bin/ulblog repair-blog-ids --real-run --verbose=True --print-json=False
```

只为 `blog_id` 为空（MISSING）的文档生成新 ID（草稿也分配）。已有的合法 `blog_id` 永不改动。它只管 `blog_id`；H1 下面的本地链接行由 `build` 写。报 INVALID 或重复的 `blog_id`（退出码 2）时什么都不会写：停下来把文件和坏值列给用户。INVALID 多半是已发布 id 的笔误，请用户改回原值；重复时也不要自己挑一个改。

### 2. 重算所有 SubGroup 的文章目录

```bash
mise exec -- .venv/bin/ulblog update-subgroup --real-run --verbose=True --print-json=False
```

按目录名顺序重写每个 SubGroup README 的 `## 文章目录`，每条链接由博文 `blog_id` 加 `mise.toml` 里的域名和 prefix 算出。必须在第 1 步之后跑：`blog_id` 还是空的博文不会进目录；`draft: true` 的博文也不进。发布页上的目录在 build 时按同一规则重新生成，README 里这份是本地副本。域名或 prefix 改过之后，也是重跑这一步。

### 3. 校验

```bash
mise run ulblog-check-all
```

`description` 还是 `""`、正文里有手写 AI 伴读链接、`updated_at` 早于 `created_at` 或在未来这类问题，工具修不了，列给用户，按 `03-document-contract` 手改。`⚠️ body changed since git HEAD but updated_at did not` 只是警告：问用户这次改动算不算实质更新、要不要把 `updated_at` 改成今天。

### 4. 可选：刷新本地链接行

新博文要在 README 里看到可点的本地链接行（以及刷新 `/ulblog-search` 的 `llms.txt`），校验通过后跑：

```bash
mise run ulblog-build-real-run
```

它只改本地文件（README 的本地链接行、`tmp/build/blogs/`、`llms.txt`），不碰 R2。

### 5. 汇报

向用户汇总：

- 新分配了多少 `blog_id`
- 更新了多少个索引页
- 校验是否全部通过，没通过的列出文件和字段

提醒用户：改动只在本地，`git diff blogs` 可以复查（尤其是 `blog_id` 那一行）；要发布到 R2 走 `/ulblog-cloud-maintain`。

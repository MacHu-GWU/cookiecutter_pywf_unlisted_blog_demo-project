---
name: ulblog-update-index
description: 批量为缺 blog_id 的博文与 SubGroup 分配 blog_id，再按 blog_id 重算所有 SubGroup 索引页的文章目录链接，最后校验。只改本地文件。
disable-model-invocation: true
allowed-tools: Read, Bash(mise run ulblog-migrate-metadata), Bash(mise run ulblog-repair-blog-ids*), Bash(mise run ulblog-update-subgroup*), Bash(mise run ulblog-check-*)
---

# 批量更新索引页

**前置加载：** 先加载 `/ulblog-blog-standard`（字段契约见 [02-document-contract.md](../ulblog-blog-standard/references/02-document-contract.md)）和 `/ulblog-cli`。

用户调用本 skill 就是同意跑下面两个只改本地文件的 real-run（repair 和 update-subgroup）。它们不碰 R2。

## 步骤

### 0. 确认没有旧格式文件

```bash
mise run ulblog-migrate-metadata
```

这是 dry-run。它列出还在用 H1 下旧 blockquote（主题 / 作者 / 更新时间 / 本文链接）的 README。一个都没有就继续。有的话先停下，把列表给用户看，问要不要跑 `mise run ulblog-migrate-metadata-real-run`；本 skill 的授权不包括它，用户点头后再请用户自己跑或在 `/ulblog-cli` 里跑。

### 1. 补 blog_id

```bash
mise run ulblog-repair-blog-ids-real-run
```

为 `blog_id` 为空或不合法的文档生成新 ID。已有的合法 `blog_id` 永不改动。它只管 `blog_id`；H1 下面的本地链接行由后面的 `build` 写，这里不管。报重复 `blog_id` 时什么都不会写，停下来把冲突的文件列给用户，不要自己挑一个改。

### 2. 重算所有 SubGroup 的文章目录

```bash
mise run ulblog-update-subgroup-real-run
```

按目录名顺序重写每个 SubGroup README 的 `## 文章目录`，每条链接由博文 `blog_id` 加 `mise.toml` 里的域名和 prefix 算出。必须在第 1 步之后跑：`blog_id` 还是空的博文不会进目录。域名或 prefix 改过之后，也是重跑这一步。

### 3. 校验

```bash
mise run ulblog-check-all
```

`description` 还是 `""`、正文里有手写 AI 伴读链接这类问题，工具修不了，列给用户，按 [02-document-contract.md](../ulblog-blog-standard/references/02-document-contract.md) 手改。

### 4. 汇报

向用户汇总：

- 新分配了多少 `blog_id`
- 更新了多少个索引页
- 校验是否全部通过，没通过的列出文件和字段

提醒用户：改动只在本地，`git diff blogs` 可以复查；要发布到 R2 走 `/ulblog-cloud-maintain`。

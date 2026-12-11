---
name: ubdemo-update-index
description: 批量修复所有博文与 SubGroup 的 blog_id 和本文链接，再重算所有 SubGroup 索引页的文章目录，最后校验。只改本地文件。
disable-model-invocation: true
allowed-tools: Read, Bash(mise run ubdemo-repair-blog-ids*), Bash(mise run ubdemo-update-subgroup*), Bash(mise run ubdemo-check-*)
---

# 批量更新索引页

**前置加载：** 先加载 `/ubdemo-blog-standard`（字段契约见 [02-document-contract.md](../ubdemo-blog-standard/references/02-document-contract.md)）和 `/ubdemo-cli`。

用户调用本 skill 就是同意跑下面两个只改本地文件的 real-run。它们不碰 R2。

## 步骤

### 1. 修复 blog_id 与本文链接

```bash
mise run ubdemo-repair-blog-ids-real-run
```

为 `blog_id` 为空或不合法的文档生成新 ID，把 `本文链接` 改写成按 `blog_id` 算出的 URL。已有的合法 `blog_id` 永不改动。报重复 `blog_id` 时什么都不会写，停下来把冲突的文件列给用户，不要自己挑一个改。

### 2. 重算所有 SubGroup 的文章目录

```bash
mise run ubdemo-update-subgroup-real-run
```

按目录名顺序重写每个 SubGroup README 的 `## 文章目录`。必须在第 1 步之后跑：`本文链接` 还是占位符的博文不会进目录。

### 3. 校验

```bash
mise run ubdemo-check-all
```

### 4. 汇报

向用户汇总：

- 新分配了多少 `blog_id`、改写了多少条本文链接
- 更新了多少个索引页
- 校验是否全部通过，没通过的列出文件和字段

提醒用户：改动只在本地，`git diff blogs` 可以复查；要发布到 R2 走 `/ubdemo-cloud-maintain`。

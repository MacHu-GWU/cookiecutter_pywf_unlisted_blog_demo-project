---
description: "ulblog CLI 与 ulblog-* mise 任务的完整参考：每个命令和 flag、需不需要 mise 环境与凭证、结果 JSON 的字段、退出码，以及哪些只改本地、哪些碰 R2、agent 能不能跑。要查某个命令怎么用、输出什么时读。"
---

# `ulblog` CLI 与 mise 任务参考

> 管辖范围：命令、参数、输出和退出码。每一步在流水线里的位置、构建清单的拒绝条件、agent 能跑什么的规则，见 [01-pipeline.md](01-pipeline.md)；上传比对、清理孤儿和搜索页的具体操作，见 [13-r2-operations.md](13-r2-operations.md)；字段的含义见 [03-document-contract.md](03-document-contract.md)。本文不复述这些规则，只说命令怎么调。

CLI 入口是 `.venv/bin/ulblog`（`mise run inst` 装好）。日常优先用 `mise run ulblog-*` 任务：它们给人看的输出（`--verbose=True --print-json=False`），并且在 mise 环境里跑，配置和凭证都在。

---

## 1. mise 任务一览

| 任务 | 做什么 | 改什么 | agent 能跑吗 |
| :--- | :--- | :--- | :--- |
| `ulblog-list-groups` / `-subgroups` / `-blogs` | 列出目录结构 | 只读 | 能 |
| `ulblog-stats` | 总篇数、每个 group 的篇数和 subgroup 数 | 只读 | 能 |
| `ulblog-check-groups` / `-subgroups` / `-blogs` | 校验对应一级的 README | 只读 | 能 |
| `ulblog-check-all` | 依次跑上面三个 check | 只读 | 能 |
| `ulblog-check-mermaid [路径]` | 用真正的 Mermaid parser 校验 mermaid 块，可只查一个目录或文件 | 只读 | 能 |
| `ulblog-build` | dry-run：repair → update-subgroup → build 各自 dry-run，再 check-all | 只读 | 能 |
| `ulblog-build-real-run` | repair → update-subgroup → check-all → build，全部 real-run，任何一步失败就停 | 本地 | 能 |
| `ulblog-deploy` | dry-run：对比 bucket，列出会上传的对象 | 只读（读 R2，要凭证） | 能 |
| `ulblog-deploy-real-run` | 上传构建产物，只上传不删除 | **R2** | **不能**，打印给用户 |
| `ulblog-all-real-run` | 依次跑 `ulblog-build-real-run` 和 `ulblog-deploy-real-run`，没有 dry-run 形式 | 本地 + **R2** | **不能**，打印给用户 |
| `ulblog-delete-orphans` | dry-run：列出 bucket 里的孤儿 | 只读（读 R2，要凭证） | 能 |
| `ulblog-delete-orphans-real-run` | 删除孤儿 | **R2，删除** | **不能**，打印给用户 |

---

## 2. 通用约定

- **dry-run 默认。** 会改状态的命令都有 `--real-run`，默认 `False`。`init` 例外，见 [01-pipeline.md](01-pipeline.md) 第 2 节。
- **两个输出开关**，互相独立：`--verbose`（默认 `False`）把逐文件的进度打到 stderr；`--print-json`（默认 `True`）把结果 JSON 打到 stdout。单值结果直接打印一行文本。
- **路径参数**：`--dir-blogs` 默认是仓库的 `blogs/`；`--dir-built` 默认是 `tmp/build/blogs/`。`init` 的 path 可以是绝对路径、仓库相对路径（`blogs/...`）或 `blogs/` 相对路径，必须落在 `blogs/` 下且符合命名规范。
- **需要 mise 环境的命令**：要 domain / prefix 的（`update-subgroup`、`build`、`build-blog-url`）和要凭证的（`publish`、`delete-orphans`，dry-run 也要）。直接调 CLI 时写成 `mise exec -- .venv/bin/ulblog ...`。`--domain`、`--prefix`、`--bucket` 可以按命令覆盖配置；凭证没有命令行参数。
- **多值参数** `--subgroups` 写成逗号分隔：`--subgroups a/b,c/d`。空字符串等于不给（不过滤）。

---

## 3. 退出码

| 退出码 | 含义 |
| :--- | :--- |
| 0 | 成功 |
| 1 | 一般失败：缺配置（报出缺的变量名）、`check` 发现问题、`init` 的 README 已存在、文件读不了、R2 API 报错（打印带 `error`、`message`、`hint` 的 JSON） |
| 2 | **安全保险拒绝执行**，什么都没写：`repair-blog-ids` 遇到 INVALID 或重复的 `blog_id`；`publish` 遇到过期构建；`delete-orphans` 遇到过期构建、没有构建产物、构建跳过了页面、或孤儿的 `blog_id` 还在非草稿 README 里。报错以 🚨 开头 |

退出码 2 永远不要绕过：按报错提示修好再重试。

---

## 4. 只读命令

```bash
.venv/bin/ulblog list groups|subgroups|blogs [--dir-blogs=...]
.venv/bin/ulblog check groups|subgroups|blogs [--dir-blogs=...]
.venv/bin/ulblog log <README 路径>
.venv/bin/ulblog new-blog-id [--length=16]
.venv/bin/ulblog is-valid-blog-id <blog_id> [--length=16]
.venv/bin/ulblog new-search-slug
mise exec -- .venv/bin/ulblog build-blog-url <blog_id> [--domain=...] [--prefix=...] [--with-index-html=True]
```

- **`check`**：有问题的文件逐个列出字段错误（例如 `metadata.description: INVALID — empty description`），最后一行汇总，有问题退出码 1。`check subgroups` 和 `check blogs` 另外查日期规则。`check blogs` 还对比 git `HEAD`，正文变了而 `updated_at` 没变的打一行 `⚠️ body changed since git HEAD but updated_at did not: <path>`，只是警告。草稿照样校验。新文件 `blog_id` 留空时报 MISSING、`init` 出来的 `description: ""` 报 INVALID，都是正常的，前者构建会补，后者要手填。
- **`log`**：一份 README 每个字段的解析结果，JSON。键是 `blog_id`、`description`、`author`、`draft`、`created_at`、`updated_at`、`h1`，每个都是 `{status, raw, value, error}`；`body` 是 `{status, error}`。文件读不了时退出码 1。
- **`new-blog-id`**：打印一个新的 16 位 `blog_id`。
- **`is-valid-blog-id`**：打印 `True` 或 `False`，只查长度和字符集。
- **`new-search-slug`**：打印一个新的 20 位搜索页 slug。结果只交给用户，不要写进任何进 git 的文件。
- **`build-blog-url`**：按配置拼出这个 `blog_id` 的公开链接。还没构建、README 里还没有本地链接行时，用它拿链接。

---

## 5. 初始化 README

```bash
.venv/bin/ulblog init group blogs/<group>
.venv/bin/ulblog init subgroup blogs/<group>/<subgroup> [--description="..."]
.venv/bin/ulblog init blog blogs/<group>/<subgroup>/<NN>-<slug> [--description="..."] [--author="UbdemoAuthor"]
```

subgroup 和 blog 写出完整的 front matter：新生成的 `blog_id`、`description`、`author`（仅 blog，默认 `UbdemoAuthor`）、`created_at` 和 `updated_at`（都是今天）。不给 `--description` 时写成 `description: ""`，`check` 会一直报它，直到填上。H1 先用目录名，之后手改。不需要 domain / prefix。已有 README.md 时报错退出（退出码 1），不覆盖。成功时打印 `Created: <path>`。

---

## 6. 本地写入命令

### `repair-blog-ids`

```bash
.venv/bin/ulblog repair-blog-ids [--dir-blogs=...] [--real-run] [--verbose] [--print-json]
```

给 MISSING 的 `blog_id` 补新值，VALID 的不动，INVALID 或重复时退出码 2、一个文件都不写（报错里列出坏值）。不需要 domain / prefix。

JSON：`real_run`；`to_update`（每项 `path`（`file://` URI）、`level`、`blog_id: {old, new}`）；`summary`（`in_scope`、`blog_id_generated`、`unreadable`、`unchanged`）。

### `update-subgroup`

```bash
mise exec -- .venv/bin/ulblog update-subgroup [--subgroups=<group>/<subgroup>,...] [--domain=...] [--prefix=...] [--dir-blogs=...] [--real-run] [--verbose] [--print-json]
```

重写 SubGroup README 的 `## 文章目录`。不给 `--subgroups` 就更新全部。名字对不上的 subgroup 和 front matter 不是合法 YAML 的文件，在 stderr 打 `⚠️` 警告。

JSON：`real_run`、`updated`、`unchanged`、`unmatched`、`unreadable`、`items`（每项 `path`、`blog_count`、`changed`）。

### `build`

```bash
mise exec -- .venv/bin/ulblog build [--domain=...] [--prefix=...] [--workers=N] [--skip-invalid=True] [--real-run] [--verbose] [--print-json]
```

渲染到 `tmp/build/blogs/`，同时写本地链接行、`llms.txt`、构建清单，配置了 slug 时写搜索页（见 [01-pipeline.md](01-pipeline.md) 第 3 节）。`--workers` 是渲染进程数，默认 CPU 核数，`--workers=1` 串行，调试用。`--skip-invalid` 默认开，没有 VALID `blog_id` 的页面跳过并记进 `skipped`。

JSON：`real_run`；`built`（每项 `md_path`、`blog_id`、`out_dir`）；`skipped`（每项 `md_path`、`reason`）；`link_updated`（刷新了本地链接行的 README，dry-run 时是会刷新的）；`llms_txt_updated`（同理）；`drafts`（被跳过的草稿）；`search_entries`（real-run 写出的搜索页收录的页面数，没写搜索页时为 0）。slug 从不出现在 JSON 里。

---

## 7. R2 命令

两者都需要三项凭证，dry-run 也一样，因为要读 bucket 来比对。real-run 只由用户跑。

### `publish`

```bash
mise exec -- .venv/bin/ulblog publish [--workers=16] [--bucket=...] [--prefix=...] [--domain=...] [--dir-built=...] [--dir-blogs=...] [--real-run] [--verbose] [--print-json]
```

上传 `tmp/build/blogs/`，只上传不删除。`--workers` 是上传线程数，默认 16。构建过期时退出码 2，报错以 `🚨 REFUSED TO PUBLISH` 开头。输出格式见 [13-r2-operations.md](13-r2-operations.md) 第 3 节。

JSON：`bucket`、`prefix`、`real_run`；`uploaded`（每项 `local_path`、`s3_key`、`s3_url`、`size`、`content_type`、`action`，`action` 是 `create` 或 `update`）；`skipped`（没变的文件，每项 `local_path`、`s3_key`、`s3_url`、`etag`）。搜索页 slug 在 JSON 里显示成 `<search-page>`。

### `delete-orphans`

```bash
mise exec -- .venv/bin/ulblog delete-orphans [--bucket=...] [--prefix=...] [--domain=...] [--dir-built=...] [--dir-blogs=...] [--real-run] [--verbose] [--print-json]
```

列出（real-run 时删除）bucket prefix 下本地最新构建里没有的对象。拒绝时退出码 2，报错以 `🚨🚨🚨 REFUSED TO DELETE 🚨🚨🚨` 开头。

JSON：`bucket`、`prefix`、`real_run`、`orphans`（孤儿的 key）、`deleted`（实际删掉的 key，dry-run 时为空）。

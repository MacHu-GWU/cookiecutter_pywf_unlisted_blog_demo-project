---
name: ulblog-cli
description: "ulblog CLI 与 ulblog-* mise 任务的使用指南。当需要列出博客结构、校验 README、初始化 README、补 blog_id、重算文章目录、构建（顺带生成 ulblog-search 的 llms.txt）或发布博客时使用。"
allowed-tools: Bash, Read
---

# ulblog CLI 使用指南

CLI 入口：`.venv/bin/ulblog`。日常操作优先用 `mise run ulblog-*` 任务，它们给人看的输出（`--verbose=True --print-json=False`），并且会加载凭证。

所有「会改写状态」的命令默认 dry-run，必须加 `--real-run` 才真正写文件或上传；对应的 mise 任务名以 `-real-run` 结尾。

## 配置从哪来

所有配置都写在 `mise.toml` 的 `[env]` 配置区, 由 `Config.load()` (`cookiecutter_pywf_unlisted_blog_demo/config.py`) 读取; 没有 `.env` 文件。

| 变量 | 来源 | 说明 |
| :--- | :--- | :--- |
| `ULBLOG_R2_BUCKET_NAME` | `mise.toml` 里直接写 | 本仓库是 `ubdemo-seed-bucket` |
| `ULBLOG_R2_DOMAIN_NAME` | `mise.toml` 里直接写 | 本仓库是 `ubdemo-blogs.example.com` |
| `ULBLOG_R2_PREFIX_NAME` | `mise.toml` 里直接写 | 本仓库是 `ubdemo-prefix/blogs` |
| `ULBLOG_R2_ACCESS_KEY` | `hst get <key_path>`（home-secret-toml） | 模板里是 `PLACEHOLDER`, 由用户换成自己的 key path |
| `ULBLOG_R2_SECRET_KEY` | 同上 | |
| `ULBLOG_R2_ENDPOINT` | 同上 | `https://<account_id>.r2.cloudflarestorage.com` |
| `ULBLOG_SEARCH_SLUG` | `mise.local.toml`（不进 git） | 可选。私人搜索页的 20 位 slug，用 `ulblog new-search-slug` 生成；不设就没有搜索页。不要打印它 |
| `ULBLOG_GITHUB_REPO_URL` | `mise.toml` 或 `mise.local.toml` | 可选。搜索页里源文件路径链到 GitHub |

这些变量只在 mise 环境里存在, 所以用 `mise run <task>` 或 `mise exec -- .venv/bin/ulblog ...`。`--bucket`、`--domain`、`--prefix` 可以按命令覆盖; 凭证没有命令行参数。缺值时命令会报出缺的变量名并退出。**永远不要 echo 或打印凭证的值**, 也不要读 `$HOME/home_secret.toml`。

公开 URL 的形状是 `https://<domain>/<prefix>/<blog_id>/index.html`，旁边的 markdown 原文是 `.../<blog_id>/index.md`。`update-subgroup`、`build`、`build-blog-url` 都按 `blog_id` 加 domain / prefix 现算链接，所以这几个命令要在 mise 环境里跑。README 里 H1 正下方的本地链接行（`🔗 <url> <!-- local-link -->`）只是给本地看的副本，由 `build`（real-run）在渲染前写入并按当前配置刷新，发布时会被去掉；dry-run 只在 JSON 的 `link_updated` 里列出会改的文件。一次性配置见 `ulblog-blog-standard` 的 [13-publishing-to-r2.md](../ulblog-blog-standard/references/13-publishing-to-r2.md)。

## 列出与统计

```bash
mise run ulblog-list-groups        # = .venv/bin/ulblog list groups
mise run ulblog-list-subgroups     # = .venv/bin/ulblog list subgroups
mise run ulblog-list-blogs         # = .venv/bin/ulblog list blogs
mise run ulblog-stats              # 总篇数、每个 group 的篇数、subgroup 数
```

## 校验

```bash
mise run ulblog-check-groups       # = .venv/bin/ulblog check groups
mise run ulblog-check-subgroups    # = .venv/bin/ulblog check subgroups
mise run ulblog-check-blogs        # = .venv/bin/ulblog check blogs
mise run ulblog-check-all          # 依次查 groups → subgroups → blogs
mise run ulblog-check-mermaid      # 全仓库 mermaid 语法
mise run ulblog-check-mermaid blogs/<group>/<subgroup>   # 只查一个路径
```

有问题的文件会列出具体字段错误（如 `metadata.description: INVALID — empty description`），失败时退出码非 0。新博文 `blog_id` 留空时在 repair 之前报 MISSING、`init` 出来的 `description: ""` 在填上之前报 INVALID，都是正常的。正文里有手写的 AI 伴读链接时 `prop.body` 报 INVALID，要删掉那条链接。

`check subgroups` 和 `check blogs` 还查日期：`updated_at` 早于 `created_at`、或任一日期在今天之后，都算错误。`check blogs` 另外对比 git `HEAD`：正文改了而 `updated_at` 没变的博文打一行 `⚠️` 警告，不算失败（`updated_at` 是手动维护的）。草稿（`draft: true`）照样校验。

看单个文件每个字段的 status / raw / value / error（JSON）：

```bash
.venv/bin/ulblog log blogs/<group>/<subgroup>/<NN>-<slug>/README.md
```

## 初始化 README

```bash
.venv/bin/ulblog init group blogs/<group>
.venv/bin/ulblog init subgroup blogs/<group>/<subgroup> --description="这个系列讲什么"
.venv/bin/ulblog init blog blogs/<group>/<subgroup>/<NN>-<slug> --description="这篇讲什么"
.venv/bin/ulblog init blog blogs/<group>/<subgroup>/<NN>-<slug> --author="某人" --description="..."
```

path 支持绝对路径、repo 相对路径（`blogs/...`）、blogs 相对路径，必须落在 `blogs/` 下且符合命名规范。subgroup 和 blog 会写出 YAML front matter：新生成的 `blog_id`、`description`、`author`（仅 blog，默认 `UbdemoAuthor`）、`created_at` 和 `updated_at`（都是今天）。不给 `--description` 时写成 `description: ""`，`check` 会一直报它，直到填上。H1 先用目录名，之后手改。init 不需要 domain / prefix。已有 README.md 时报错退出，不会覆盖。

## 补 blog_id

```bash
.venv/bin/ulblog repair-blog-ids                # dry-run，看哪些文件要改
.venv/bin/ulblog repair-blog-ids --real-run     # 真正写入（只改本地文件）
```

规则：VALID `blog_id` 永不动；只给 MISSING 的生成新 ID。发现 INVALID 或重复的 `blog_id` 立即报错退出（退出码 2），不写任何文件，报错里会列出坏值：INVALID 的 id 多半是已发布 id 的笔误，要人手改回原值，不要换新 id。它只管 `blog_id`，不碰链接，也不需要 domain / prefix。`draft: true` 的博文照样分配 `blog_id`。回写时 front matter 会按固定顺序规整，正文不动。域名或 prefix 改了不用跑它，重跑 update-subgroup 和 build 就行。

## 重算 SubGroup 的文章目录

```bash
mise exec -- .venv/bin/ulblog update-subgroup               # dry-run
mise exec -- .venv/bin/ulblog update-subgroup --real-run    # 真正写入（只改本地文件）

# 只更新指定的 subgroup，<group>/<subgroup> 全名，多个用逗号分隔
mise exec -- .venv/bin/ulblog update-subgroup --subgroups sample-group/sample-subgroup --real-run
```

扫描每个 subgroup 下的博文，按目录名顺序重写 README 的 `## 文章目录`，每条链接由博文的 `blog_id` 加配置里的 domain / prefix 算出（`--domain`、`--prefix` 可覆盖）。`blog_id` 或 H1 不合法的博文、`draft: true` 的博文不进目录，所以**先 repair 再 update-subgroup**，顺序不能反。build 时发布页上的文章目录和 AI 伴读提示词按同一套规则重新生成，所以线上两份列表始终一致；README 里的目录只是本地副本。

## 构建 HTML

```bash
mise run ulblog-build               # dry-run：repair → update-subgroup → build 各自 dry-run，再 check-all
mise run ulblog-build-real-run      # repair → update-subgroup → check-all → build，全部 real-run（只改本地）
mise exec -- .venv/bin/ulblog build --real-run --workers=1 --verbose   # 只跑 build 一步，串行，调试用
```

`ulblog-build-real-run` 是发布前的完整本地流水线，任何一步失败就停；它只改本地文件，agent 可以跑。build 这一步需要 domain / prefix（来自配置，`--domain`、`--prefix` 可覆盖），因为页面头部和 AI 伴读提示词里是绝对链接。real-run 会清空 `tmp/build/blogs/`，每个 `tmp/build/blogs/<blog_id>/` 里有：

- `index.html`：渲染后的页面，H1 下面自动加了页面信息卡片（主题、作者、发布于、更新于、本文链接、`📖🤖 AI 伴读` 行，以及 `ID` / `Copy link` / `Copy raw link` / `Copy share text` / `raw ↗` 按钮）；`<head>` 里有 Open Graph 标签（`og:title`、`og:description`、`og:type`、`og:url`，`og:url` 是本页自己的地址）；有 mermaid 块的页面才加载 mermaid.js；
- `index.md`：博文是源 README.md 去掉本地链接行后的拷贝；subgroup 的 `## 文章目录` 换成 build 时重新生成的目录，所以可能和 README 不同。会一起发布；
- 同目录的资源文件（图片、`.py`、`*-viz.html`）。`_plan.md` 和其他 `.md` 永远不拷贝。

只要 `blog_id` VALID 且不是草稿就会构建，其他字段不合法时页面上省略对应部分；字段合规由 `check` 管。`draft: true` 的博文不构建、不写本地链接行、不进文章目录和 `llms.txt`。

real-run 还会在输出目录**旁边**（不在里面）写 `tmp/build/blogs-manifest.json`：domain、prefix、源文件指纹（每个 README.md 和可拷贝资源的路径 / 大小 / mtime，`_plan.md` 不算）、被跳过的页面和草稿。publish 和 delete-orphans 靠它判断构建是否过期。

build 还会把 `llms.txt`（每个系列一行）和 `llms-full.txt`（系列加下面的每篇）写进 `.claude/skills/ulblog-search/`，给 `/ulblog-search` 查资料用。每行是 `- <blog_id> <标题> | <description>`，地址模板只在文件开头写一次。这两个文件列出了全部文章，**只留在本地（已 git-ignore），永远不上 R2**，也不要手改。内容没变就不重写。

结果 JSON 的字段：`real_run`、`built`（`md_path` / `blog_id` / `out_dir`）、`skipped`（`md_path` / `reason`）、`link_updated`、`llms_txt_updated`；dry-run 时后两项列出会改的文件。

## 发布到 R2（会改外部服务）

```bash
mise run ulblog-deploy                     # dry-run：对比 bucket，列出会上传的对象（只读 R2）
mise run ulblog-deploy-real-run            # 上传，只上传不删除（用户自己跑）
mise run ulblog-all-real-run               # build-real-run 加 deploy-real-run 两步连着跑（用户自己跑）
mise run ulblog-delete-orphans             # dry-run：列出 bucket 里本地没有的对象
mise run ulblog-delete-orphans-real-run    # 删除孤儿（破坏性，用户自己跑）
```

**deploy 和 delete-orphans 的 dry-run 也要读 bucket，所以同样需要三项凭证。**

两者都先查构建清单，以下情况拒绝继续、退出码 2：没有清单、清单里的 domain / prefix 和当前配置不同、build 之后 `blogs/` 下的 README 或资源改过（过期构建）。delete-orphans 另外在这些情况下拒绝：`tmp/build/blogs/` 里一个 `index.html` 都没有；上次 build 跳过了页面（`blog_id` 不合法，它们在 R2 上的对象会被误当孤儿）；某个孤儿的 `blog_id` 仍出现在一个非草稿 README 的原文里。要下线一篇博文，给它加 `draft: true`，重新 build，再删孤儿。被拒绝时先跑 `mise run ulblog-build-real-run`。

**凡是会写 R2 的 real-run（`ulblog-deploy-real-run`、`ulblog-all-real-run`、`ulblog-delete-orphans-real-run`），agent 不自己跑**：跑 dry-run、给用户看报告、把 real-run 命令交给用户自己执行。流程见 `/ulblog-cloud-maintain`。

直接调 CLI 时, 凭证从 mise 环境读取, 不用传参; `--dir-blogs` 默认是仓库的 `blogs/`:

```bash
mise exec -- .venv/bin/ulblog publish --verbose=True --print-json=False
```

## 小工具

```bash
.venv/bin/ulblog new-blog-id                        # 生成一个 16 位 blog_id
.venv/bin/ulblog is-valid-blog-id KiD5drreWe3gqKtd  # 校验格式
mise exec -- .venv/bin/ulblog build-blog-url KiD5drreWe3gqKtd    # 拼出公开 URL（需要 domain / prefix）
.venv/bin/ulblog new-search-slug                    # 生成私人搜索页的 20 位 slug（结果只给用户，别写进 git）
```

## 常用 flag

| Flag | 默认 | 说明 |
| :--- | :--- | :--- |
| `--real-run` | False | 默认 dry-run，加了才真正写文件或上传 |
| `--verbose` | False | 在 stderr 打印中间过程 |
| `--print-json` | True | 在 stdout 输出结果 JSON，脚本可以解析 |

## 典型工作流

写完博文后（本地部分，agent 可以跑）：

```bash
mise run ulblog-build-real-run   # repair → update-subgroup → check-all → build
```

提醒用户 `git diff blogs` 复查并提交 repair / update-subgroup 改动的 README。

发布（用户自己跑 real-run）：

```bash
mise run ulblog-deploy            # 看报告
mise run ulblog-deploy-real-run   # 用户执行
```

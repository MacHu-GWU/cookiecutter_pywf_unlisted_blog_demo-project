---
name: ubdemo-cli
description: "ubdemo CLI 与 ubdemo-* mise 任务的使用指南。当需要列出博客结构、校验 README、初始化 README、修复 blog_id、重算文章目录、生成索引、构建或发布博客时使用。"
allowed-tools: Bash, Read
---

# ubdemo CLI 使用指南

CLI 入口：`.venv/bin/ubdemo`。日常操作优先用 `mise run ubdemo-*` 任务，它们给人看的输出（`--verbose=True --print-json=False`），并且会加载凭证。

所有「会改写状态」的命令默认 dry-run，必须加 `--real-run` 才真正写文件或上传；对应的 mise 任务名以 `-real-run` 结尾。

## 配置从哪来

所有配置都写在 `mise.toml` 的 `[env]` 配置区, 由 `Config.load()` (`cookiecutter_pywf_unlisted_blog_demo/config.py`) 读取; 没有 `.env` 文件。

| 变量 | 来源 | 说明 |
| :--- | :--- | :--- |
| `UBDEMO_R2_BUCKET_NAME` | `mise.toml` 里直接写 | 本仓库是 `ubdemo-seed-bucket` |
| `UBDEMO_R2_DOMAIN_NAME` | `mise.toml` 里直接写 | 本仓库是 `ubdemo-blogs.example.com` |
| `UBDEMO_R2_PREFIX_NAME` | `mise.toml` 里直接写 | 本仓库是 `ubdemo-prefix/blogs` |
| `UBDEMO_R2_ACCESS_KEY` | `hst get <key_path>`（home-secret-toml） | 模板里是 `PLACEHOLDER`, 由用户换成自己的 key path |
| `UBDEMO_R2_SECRET_KEY` | 同上 | |
| `UBDEMO_R2_ENDPOINT` | 同上 | `https://<account_id>.r2.cloudflarestorage.com` |

这些变量只在 mise 环境里存在, 所以用 `mise run <task>` 或 `mise exec -- .venv/bin/ubdemo ...`。`--bucket`、`--domain`、`--prefix` 可以按命令覆盖; 凭证没有命令行参数。缺值时命令会报出缺的变量名并退出。**永远不要 echo 或打印凭证的值**, 也不要读 `$HOME/home_secret.toml`。

公开 URL 的形状是 `https://<domain>/<prefix>/<blog_id>/index.html`。一次性配置见 `docs/source/03-Publishing-To-R2/index.rst`。

## 列出与统计

```bash
mise run ubdemo-list-groups        # = .venv/bin/ubdemo list groups
mise run ubdemo-list-subgroups     # = .venv/bin/ubdemo list subgroups
mise run ubdemo-list-blogs         # = .venv/bin/ubdemo list blogs
mise run ubdemo-stats              # 总篇数、每个 group 的篇数、subgroup 数
```

## 校验

```bash
mise run ubdemo-check-groups       # = .venv/bin/ubdemo check groups
mise run ubdemo-check-subgroups    # = .venv/bin/ubdemo check subgroups
mise run ubdemo-check-blogs        # = .venv/bin/ubdemo check blogs
mise run ubdemo-check-all          # 依次查 groups → subgroups → blogs
mise run ubdemo-check-mermaid      # 全仓库 mermaid 语法
mise run ubdemo-check-mermaid blogs/<group>/<subgroup>   # 只查一个路径
```

有问题的文件会列出具体字段错误，失败时退出码非 0。新博文的 `blog_id` 留空、`本文链接` 还是占位符时，在 repair 之前报错是正常的。

看单个文件每个字段的 status / raw / value / error（JSON）：

```bash
.venv/bin/ubdemo log blogs/<group>/<subgroup>/<NN>-<slug>/README.md
```

## 初始化 README

```bash
.venv/bin/ubdemo init group blogs/<group>
.venv/bin/ubdemo init subgroup blogs/<group>/<subgroup>
.venv/bin/ubdemo init blog blogs/<group>/<subgroup>/<NN>-<slug>
.venv/bin/ubdemo init blog blogs/<group>/<subgroup>/<NN>-<slug> --author="某人"
```

path 支持绝对路径、repo 相对路径（`blogs/...`）、blogs 相对路径，必须落在 `blogs/` 下且符合命名规范。subgroup 和 blog 会直接生成 `blog_id` 和 `本文链接`，H1 先用目录名，之后手改；作者默认 `UbdemoAuthor`。已有 README.md 时报错退出，不会覆盖。

## 修复 blog_id 与本文链接

```bash
mise run ubdemo-repair-blog-ids             # dry-run，看哪些文件要改
mise run ubdemo-repair-blog-ids-real-run    # 真正写入（只改本地文件）
```

规则：VALID `blog_id` 永不动；MISSING / INVALID 生成新 ID；`本文链接` 不等于按 `blog_id` 算出的 URL 时改写；发现重复 `blog_id` 立即报错，不写任何文件。域名或 prefix 改了之后也是跑它。

## 重算 SubGroup 的文章目录

```bash
mise run ubdemo-update-subgroup             # dry-run
mise run ubdemo-update-subgroup-real-run    # 真正写入（只改本地文件）

# 只更新指定的 subgroup，<group>/<subgroup> 全名，多个用逗号分隔
.venv/bin/ubdemo update-subgroup --subgroups sample-group/sample-subgroup --real-run
```

扫描每个 subgroup 下的博文，按目录名顺序重写 `## 文章目录`。没通过检查的博文（比如 `本文链接` 还是占位符）不进目录，所以**先 repair 再 update-subgroup**，顺序不能反。

## 生成博客索引

```bash
mise run ubdemo-generate-index                   # 写到 tmp/blog-index.md
.venv/bin/ubdemo generate-index --out=-          # 打到 stdout
.venv/bin/ubdemo generate-index --out=my-index.md
```

## 构建 HTML

```bash
mise run ubdemo-build               # dry-run，列出会被渲染的博文
mise run ubdemo-build-real-run      # 清空 tmp/blogs/ 并渲染到 tmp/blogs/<blog_id>/（只改本地）
.venv/bin/ubdemo build --real-run --workers=1 --verbose   # 串行，调试用
```

## 发布到 R2（会改外部服务）

```bash
mise run ubdemo-publish                    # dry-run：对比 bucket，列出会上传的对象
mise run ubdemo-publish-real-run           # 上传，只上传不删除
mise run ubdemo-delete-orphans             # dry-run：列出 bucket 里本地没有的对象
mise run ubdemo-delete-orphans-real-run    # 删除孤儿（破坏性）
mise run ubdemo-all                        # repair → update-subgroup → build → publish，全部 dry-run
mise run ubdemo-all-real-run               # 同上，全部 real-run
mise run ubdemo-deploy-real-run            # repair + update-subgroup 的 real-run，再跑 ubdemo-all-real-run
```

**publish 和 delete-orphans 的 dry-run 也要读 bucket，所以同样需要三项凭证。**

**凡是会写 R2 的 real-run（`ubdemo-publish-real-run`、`ubdemo-all-real-run`、`ubdemo-delete-orphans-real-run`、`ubdemo-deploy-real-run`），agent 不自己跑**：跑 dry-run、给用户看报告、把 real-run 命令交给用户自己执行。流程见 `/ubdemo-cloud-maintain`。delete-orphans 前必须先 `mise run ubdemo-build-real-run`；`tmp/blogs/` 里一个 `index.html` 都没有时命令会拒绝继续。

直接调 CLI 时, 凭证从 mise 环境读取, 不用传参:

```bash
mise exec -- .venv/bin/ubdemo publish --verbose=True --print-json=False
```

## 小工具

```bash
.venv/bin/ubdemo new-blog-id                        # 生成一个 16 位 blog_id
.venv/bin/ubdemo is-valid-blog-id KiD5drreWe3gqKtd  # 校验格式
.venv/bin/ubdemo build-blog-url KiD5drreWe3gqKtd    # 拼出公开 URL
```

## 常用 flag

| Flag | 默认 | 说明 |
| :--- | :--- | :--- |
| `--real-run` | False | 默认 dry-run，加了才真正写文件或上传 |
| `--verbose` | False | 在 stderr 打印中间过程 |
| `--print-json` | True | 在 stdout 输出结果 JSON，脚本可以解析 |

## 典型工作流

写完博文后（本地部分，用户同意后 agent 可以跑）：

```bash
mise run ubdemo-repair-blog-ids-real-run
mise run ubdemo-update-subgroup-real-run
mise run ubdemo-check-all
```

发布（用户自己跑 real-run）：

```bash
mise run ubdemo-all            # 看报告
mise run ubdemo-all-real-run   # 用户执行
```

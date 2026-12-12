# 从零到上线：日常流程

> 管辖范围：装环境、建第一篇、构建预览、上线的先后顺序，以及常用的只读命令。每一步的规则在别的 reference：目录见 [01-repository-layout.md](01-repository-layout.md)，字段见 [02-document-contract.md](02-document-contract.md)，发布配置与部署见 [13-publishing-to-r2.md](13-publishing-to-r2.md)。命令的全部参数见 `/ulblog-cli`。

所有命令都通过 [mise](https://mise.jdx.dev/) 跑。每个会改文件或 bucket 的命令都有两种形式：短名字是 dry-run，只报告会发生什么；带 `-real-run` 的才真正动手。

---

## 1. 安装

```bash
mise run inst
```

它建 `.venv/`，把 `ulblog` CLI 装进 `.venv/bin/`。

仓库自带一篇示例 `blogs/sample-group/sample-subgroup/01-markdown-rendering-showcase/`，用到了渲染器支持的每一个特性，构建它是看页面长什么样最快的办法。

---

## 2. 第一篇

用 CLI 建目录和 `README.md`。subgroup 和 blog 会直接生成新的 `blog_id`，写好 front matter，日期填今天：

```bash
.venv/bin/ulblog init group blogs/my-group
.venv/bin/ulblog init subgroup blogs/my-group/my-series --description="这个系列讲什么."
.venv/bin/ulblog init blog blogs/my-group/my-series/01-my-first-post --description="这篇讲什么."
```

`--author` 不给时默认 `UbdemoAuthor`。改 H1，写正文（[03-heading.md](03-heading.md)、[04-writing-style.md](04-writing-style.md)）。还没写完、不想发布的，在 front matter 加 `draft: true`。

---

## 3. 构建与预览

```bash
mise run ulblog-build              # dry-run：看会补哪些 blog_id、刷新哪些目录、渲染哪些页
mise run ulblog-build-real-run     # repair-blog-ids → update-subgroup → check-all → build
mise run ulblog-check-mermaid      # 动过 mermaid 块就跑，退出码必须为 0
```

构建只改本地文件，用户同意后 agent 可以跑。产物在 `tmp/build/blogs/<blog_id>/`，在浏览器里打开 `index.html` 检查。之后 `git diff blogs` 复查工具回写的 `blog_id`、`## 文章目录` 和本地链接行，提交。

---

## 4. 上线

```bash
mise run ulblog-deploy             # dry-run：对比 bucket，列出会上传的对象（agent 可跑）
mise run ulblog-deploy-real-run    # 上传（只由用户跑）
mise run ulblog-all-real-run       # 构建加上传，两步连着跑（只由用户跑）
```

第一次上线前先做完 [13-publishing-to-r2.md](13-publishing-to-r2.md) 第 1 节的一次性配置。删文章、换图、下线一篇之后的清理，见同一份的第 5 节。

---

## 5. 常用只读命令

| 命令 | 输出 |
| :--- | :--- |
| `mise run ulblog-list-blogs` | 所有 group、subgroup、blog（还有 `ulblog-list-groups`、`ulblog-list-subgroups`） |
| `mise run ulblog-stats` | 每个 group 的博文数和 subgroup 数 |
| `mise run ulblog-check-all` | 三级 README 的校验（也可分开跑 `ulblog-check-groups/subgroups/blogs`） |
| `.venv/bin/ulblog log <path>` | 一份 `README.md` 每个字段的解析状态，JSON |
| `.venv/bin/ulblog new-blog-id` | 一个新的随机 `blog_id` |
| `mise exec -- .venv/bin/ulblog build-blog-url <blog_id>` | 这个 `blog_id` 的公开链接 |

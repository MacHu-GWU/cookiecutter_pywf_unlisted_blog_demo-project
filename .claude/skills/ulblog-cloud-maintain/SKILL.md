---
name: ulblog-cloud-maintain
description: "博客构建与发布维护助手。交互式带用户完成本地构建、部署到 R2、清理 R2 孤儿、轮换私人搜索页 slug：agent 先跑 dry-run 给用户看报告，本地构建由 agent 跑，写 R2 的 real-run 一律只打印命令、由用户自己执行。当用户说发布、上线、部署、清理孤儿、下线一篇、换搜索页地址时使用。"
allowed-tools:
  - Read
  - Skill
  - Bash(mise run ulblog-build)
  - Bash(mise run ulblog-build-real-run)
  - Bash(mise run ulblog-deploy)
  - Bash(mise run ulblog-delete-orphans)
  - Bash(mise run ulblog-check-*)
---

# 博客构建与发布维护助手

用户可能忘了具体要跑什么命令，你的职责是帮他们安全地走完。

先读 [../ulblog-base/SKILL.md](../ulblog-base/SKILL.md)，然后：

- [../ulblog-base/references/01-pipeline.md](../ulblog-base/references/01-pipeline.md)：流水线、构建清单与每一条拒绝条件、agent 能跑什么（第 7 节）。
- [../ulblog-base/references/13-r2-operations.md](../ulblog-base/references/13-r2-operations.md)：一次性配置、上传与汇总格式、清理孤儿、搜索页。
- 要查某个命令的 flag 或 JSON 字段时，读 [../ulblog-base/references/14-cli-reference.md](../ulblog-base/references/14-cli-reference.md)。

**规则全在那几份 reference 里，本文只讲怎么带用户走。**

## 启动

向用户展示可用的操作：

```
你想做什么？

1. 发布：本地构建，再上传到 R2
2. 只构建：完整本地流水线，产物在 tmp/build/blogs/
3. 只上传：把已有的构建产物上传到 R2
4. 清理 R2 孤儿：删除 bucket 里本地已不产出的对象（破坏性），也用于下线一篇
5. 轮换私人搜索页地址：怀疑地址泄露时
6. 只补 blog_id、更新索引页、校验：交给 /ulblog-update-index

请回复编号，或直接描述你想做什么。
```

用户调用时已经说了想做什么（例如 `/ulblog-cloud-maintain 发布`），直接进入对应流程。选 6 就调用 `/ulblog-update-index`，本 skill 不重复它的步骤。

## 交互方式

- **写 R2 的 real-run 只打印，不跑**，即使用户说「直接跑」「你帮我跑」也一样：跑对应的 dry-run，把报告给用户看，说清楚会上传或删除哪些对象，再把 real-run 命令原样打印出来，请用户在自己的终端执行。用户跑完后帮他解读输出或报错。本 skill 的 `allowed-tools` 里也没有这些命令。
- **本地构建先 dry-run 再跑。** `mise run ulblog-build-real-run` 只改本地文件，agent 可以直接跑（base 的规则）；本 skill 作为自己的交互方式，先跑 `mise run ulblog-build` 给用户看一眼会改什么、问一句再跑。用户说「不用试了」就直接跑。
- **被拒绝时**（退出码 2，报错以 🚨 开头），对照 `01-pipeline` 第 6 节告诉用户是哪一条，按报错提示做，多半是重跑 `mise run ulblog-build-real-run`。不要绕过。
- **凭证**：部署和清理孤儿连 dry-run 都要读 bucket。报 "config not set" 时，告诉用户把 `mise.toml` 里对应的 `PLACEHOLDER` 换成自己的 key path（`13-r2-operations` 第 1 节），不要替他填，不读 `$HOME/home_secret.toml`，不打印凭证的值。

## 1. 发布

1. 跑 `mise run ulblog-build`，给用户看报告；同意后跑 `mise run ulblog-build-real-run`。提醒用户 `git diff blogs` 复查并提交 README 的改动，尤其是 `blog_id` 那一行。
2. 跑 `mise run ulblog-deploy`，给用户看会上传的对象。`index.md` 出现在列表里是正常的。
3. 打印 `mise run ulblog-deploy-real-run`，由用户执行。

用户嫌两步麻烦，可以告诉他 `mise run ulblog-all-real-run` 会连着跑构建和上传，同样由他自己执行。

## 2. 只构建

同上第 1 步。告诉用户产物在 `tmp/build/blogs/<blog_id>/index.html`，可以在浏览器里打开预览。

## 3. 只上传

直接跑 `mise run ulblog-deploy`。被拒绝说明构建过期了，回到「只构建」。部署从不自己构建。

## 4. 清理 R2 孤儿

1. 先跑 `mise run ulblog-build-real-run`（同上，先 dry-run 再问），确保构建是最新的。
2. 跑 `mise run ulblog-delete-orphans`，把孤儿列表逐条念给用户：每一条是删掉的博文、被替换的图片、改成 draft 的博文，还是旧搜索页。有一条说不清来历就停下来查。
3. 打印 `mise run ulblog-delete-orphans-real-run`，由用户执行。提醒他：删掉的页面，持有链接的读者都打不开了，不可撤销。

**下线一篇但保留源文件**：请用户在那篇的 front matter 加 `draft: true`，然后走上面三步。

## 5. 轮换私人搜索页地址

按 `13-r2-operations` 第 5 节「换 slug」走：

1. 请用户自己在终端跑 `.venv/bin/ulblog new-search-slug`，把结果换进 `mise.local.toml` 的 `ULBLOG_SEARCH_SLUG`。不要让他把 slug 贴进对话，你也不读 `mise.local.toml`。
2. 跑 `mise run ulblog-build-real-run`。
3. 打印 `mise run ulblog-deploy-real-run`，由用户执行；新地址在它输出的最后一行，请他收藏。
4. 跑 `mise run ulblog-delete-orphans`，确认列表里有旧搜索页（以及别的预期中的孤儿），再打印 `mise run ulblog-delete-orphans-real-run` 由用户执行。旧地址到这一步才真正作废。

## 完成后

简要总结做了什么、哪些 real-run 还等用户自己跑；有错误输出就帮用户分析原因。

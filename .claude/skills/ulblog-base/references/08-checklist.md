---
description: "单篇博文的收工检查清单：结构与 front matter、标题、正文、例子、Mermaid、资源文件，每组标了规则出处。写完或审阅一篇博文后逐项过一遍。"
---

# 收工检查清单

> 写完或审阅一篇博客后逐项过一遍。每一条背后的规则和理由在别的 reference 里，条目组后面标了出处。机器能查的部分先跑：
>
> ```bash
> .venv/bin/ulblog log blogs/<group>/<subgroup>/<NN>-<slug>/README.md
> mise run ulblog-check-all
> mise run ulblog-check-mermaid
> ```
>
> **本清单只管单篇。** 一个系列合起来看才暴露的问题，由本 skill 后面的统稿 reference 管。

---

## 1. 结构

- [ ] 路径符合 `blogs/<group>/<subgroup>/<NN>-<slug>/README.md`，目录名是 H1 的英文 slug。
- [ ] 文件第一行是 `---`（YAML front matter 起始），字段按 `blog_id`、`description`、`author`、`created_at`、`updated_at` 的顺序排（SubGroup 没有 `author`），可选的 `draft: true` 在最后；要发布的博文没有残留 `draft: true`。
- [ ] `blog_id`：新博客留空或由 `init` 生成，已有 ID 的**没有被修改过**（`git diff` 里 `blog_id` 那一行没变）。
- [ ] `description` 填了一到两句话，不是 `""`；系列博文和 `_plan.md` 篇目总览表那句一致。
- [ ] `author` 填了（默认 `UbdemoAuthor`）。
- [ ] 日期格式 `YYYY-MM-DD`。`created_at` 是创建那天、没被改过；正文有实质改动的话 `updated_at` 是当天；`updated_at` 不早于 `created_at`，两个都不在今天之后。
- [ ] H1 下面直接是正文：没有手写的作者、日期、本文链接。本地链接行只由构建写，没有手写或手改过。
- [ ] 正文里没有手写的 AI 伴读链接（`chatbot-deeplink-fallback#q=`），也没有「让 AI 带你读」之类的引导语。页面头部和 AI 伴读由构建生成。
- [ ] 如果动的是 SubGroup 索引页：`## 文章目录` 仍是最后一个 section，内容没被手改。

出处：[02-repository-layout.md](02-repository-layout.md)、[03-document-contract.md](03-document-contract.md)

---

## 2. 标题

- [ ] H1 唯一，不含破折号、引号、方括号，只有逗号和冒号。
- [ ] H2 全部带 `1.` `2.` `3.` 编号，两个 H2 之间有 `---` 分隔。
- [ ] H3 默认不带数字，除非是强并列序列。
- [ ] 没有 H4 及以下层级。

出处：[04-heading.md](04-heading.md)

---

## 3. 正文

- [ ] 正文没有破折号（`—` `–` `-`）。
- [ ] 没有 ASCII 图、ASCII 表格、ASCII 装饰、复杂多层嵌套。
- [ ] 嵌套列表缩进 4 个空格。
- [ ] 默认体裁是叙述性段落，bullet 只用在强并列清单和需要回查的地方。
- [ ] 逐字引用的外部材料用代码块，人物说的话和展示出来的文档用引用块。
- [ ] 同一节里没有连着堆两种以上的非段落元素（展品那一条例外）。
- [ ] 流程图用 Mermaid，数据用 Markdown 表格。

出处：[07-writing-style.md](07-writing-style.md)

---

## 4. 例子

- [ ] 每个方法后面都跟了一个具体到有时间、地点、人物的例子，构造的例子也算。
- [ ] 构造的例子把材料原文单独框出来了，涉及负面判断的公司名做了虚化。

出处：[07-writing-style.md](07-writing-style.md)

---

## 5. Mermaid

- [ ] 图结构简单，没有不必要的交叉汇流。
- [ ] **`mise run ulblog-check-mermaid` 退出码为 0。** 带圆括号、方括号的标签加了双引号。

出处：[06-mermaid.md](06-mermaid.md)

---

## 6. 资源文件

只在这篇带了图片、代码附件或 HTML 附页时才需要过：

- [ ] 资源文件平铺在博客目录下，没有子目录，用相对路径引用。
- [ ] 扩展名在白名单里（`.png` `.jpg` `.jpeg` `.webp` `.svg` `.py`，附页 `*-viz.html`）。
- [ ] 图片已经压缩过，任何单个文件不超过 5 MB。
- [ ] 附页自包含（CSS/JS 内联）、底部有回到 `index.html` 的链接。

出处：[05-assets.md](05-assets.md)

---

不在清单里的：跨篇链接。不手写是建议，不是检查项，见 [07-writing-style.md](07-writing-style.md) 第 6 节。

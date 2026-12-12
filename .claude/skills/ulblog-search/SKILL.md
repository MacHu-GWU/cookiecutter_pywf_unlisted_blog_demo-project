---
name: ulblog-search
description: "从本仓库已发布的 unlisted 博客里查资料回答问题：读本 skill 目录下的 llms.txt 索引，挑出相关的系列和文章，读线上正文，用用户的语言回答并给出处。当用户问「博客里怎么说」「我写过 xxx 吗」「在博客里搜一下」「查一下我的博客」时使用。"
allowed-tools: Read, Bash(curl -sS https://*), Bash(mise run ulblog-build-real-run)
---

> Usage: `/ulblog-search [question]`

# 在博客里查资料

只根据已发布的博文回答，不用训练数据冒充。只读；写博文走 `/ulblog-write-blog`。

问题：$ARGUMENTS（为空就用对话里的提问）

## 1. 读索引

本 skill 目录下有两个文件，由 `ulblog build` 生成（`mise run ulblog-build-real-run`），不要手改：

| 文件 | 内容 |
| :--- | :--- |
| `llms.txt` | 每个系列（subgroup）一行 |
| `llms-full.txt` | 每个系列一行，系列下的每篇文章缩进在它下面 |

先用 Read 整份读 `llms.txt`。系列标题不够判断时，再读 `llms-full.txt`。两个文件都很小，每次读完整份，不要凭记忆。

每行的格式是 `- <blog_id> <标题> | <description>`。文件开头写着正文和网页的地址模板，**地址只写在那里一次**，后面的行只有 blog_id。

文件不存在，或用户说刚写了新文章，就先跑 `mise run ulblog-build-real-run`。它只改本地文件、不碰 R2，agent 可以直接跑。注意它只刷新本地索引，新文章要等用户部署之后线上才读得到。

## 2. 挑文章

- 按标题和 description 挑 1 到 3 篇。英文提问先把关键词翻成中文再匹配，技术名词原样也匹配一遍。
- 只定位到系列时，读系列页的正文：它的文章目录列出了这个系列的全部文章。

## 3. 读正文

把 blog_id 填进 llms.txt 开头的正文地址模板（`.../<blog_id>/index.md`），然后：

```bash
curl -sS <正文地址>
```

- 用 `curl`，不要用 WebFetch：WebFetch 会先让模型摘要，可能丢内容。
- 返回的是 markdown 原文，就是 README 去掉本地链接行之后的内容。
- 没答完就换关键词或换一篇继续，直到答完或确认博客里没有。
- 线上 404：说明这篇还没发布。在本仓库里工作时可以改读 `blogs/` 下对应的 README，回答里要说明内容来自未发布的本地稿。

## 4. 回答

- 用用户的语言回答。每个要点后附来源网页，用 llms.txt 开头的网页地址模板（`.../<blog_id>/index.html`）拼出来。
- 没找到就说"博客里没有找到"，并列出查过的文章。用自己的知识补充时，标明哪部分不来自博客。

## 不要外传索引

这两个文件列出了每一篇文章，等于一把能打开全部博文的总钥匙（为什么它们只留在本地，见 `ulblog-base` 的 `00-design` 第 8 节）。只给用户引用用到的那几篇的链接，不要把整份索引、或某个系列以外的文章列表贴给别人，也不要把这两个文件上传或发布到任何地方。

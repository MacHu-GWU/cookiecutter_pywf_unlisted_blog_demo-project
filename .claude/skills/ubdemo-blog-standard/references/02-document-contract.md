# 三种 README 的字段契约

> 管辖范围：frontmatter、属性区、索引页的结构，以及可以直接照抄的模板。目录怎么摆见 [01-repository-layout.md](01-repository-layout.md)，正文怎么写见 [04-writing-style.md](04-writing-style.md)。用户文档的对应部分在 `docs/source/02-Writing-A-Blog/index.rst`。

三种 README.md 对应三种层级，格式各不相同。合规与否以 `mise run ubdemo-check-all` 为准，单个文件哪个字段出了问题用 `.venv/bin/ubdemo log <path>` 看。

---

## 1. Group README

只有标题和正文，没有 YAML frontmatter，不参与构建。

```markdown
# 示例分组

这一组放的是 ... 相关的系列.
```

不放任何结构化字段，因为 group 不需要被程序处理，也不应该被发布。不要列出下级 subgroup。

---

## 2. SubGroup README

一个博客系列的索引页，参与构建并发布为 HTML。

````markdown
---
blog_id:
---

# 示例主题一

> - **主题**: <一两句话说明这个系列讲什么>
> - **更新时间**: <YYYY-MM-DD>
> - **本文链接**: [LINK_PLACE_HOLDER](LINK_PLACE_HOLDER)

系列介绍 ...

## 文章目录

- [第一篇博文的 H1](https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/<blog_id>/index.html)
- [第二篇博文的 H1](https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/<blog_id>/index.html)
````

结构说明：

- **YAML frontmatter**：只有 `blog_id`。
- **H1**：系列名称。
- **属性区**（紧跟 H1 的 blockquote）：主题、更新时间、本文链接。SubGroup 没有作者字段。
- **正文**：对该系列的简要介绍。
- **`## 文章目录`**：由 `mise run ubdemo-update-subgroup-real-run` 从本 subgroup 下的博文按目录名顺序重写，**不要手改**。没通过检查的博文（例如 `本文链接` 还是占位符）不会进目录。

位置约束：**`## 文章目录` 必须是最后一个 section**，它下面不再有别的 H2。

新建 SubGroup README 可以用 `.venv/bin/ubdemo init subgroup blogs/<group>/<subgroup>`，它会直接生成 `blog_id` 和链接，H1 先用目录名，之后手改。

---

## 3. Blog README

单篇博文，参与构建并发布为 HTML。

````markdown
---
blog_id:
---

# 示例文章一: Markdown 渲染特性一览

> - **主题**: <1 到 2 句话描述本文主题>
> - **作者**: UbdemoAuthor
> - **更新时间**: <YYYY-MM-DD>
> - **本文链接**: [LINK_PLACE_HOLDER](LINK_PLACE_HOLDER)

开篇导语 ...

## 1. 第一节

...

---

## 2. 第二节

...
````

结构说明：

- **YAML frontmatter**：只有 `blog_id`。
- **H1**：博文标题，规则见 [03-heading.md](03-heading.md)。
- **属性区**（紧跟 H1 的 blockquote）：主题、作者、更新时间、本文链接。
- **正文**：主体内容。页面顶部的目录只收录 H2，由渲染器自动生成。

---

## 4. 字段的填写规则

**`blog_id`**。新建博客时**留空**，写成 `blog_id:` 后面不跟任何东西，`mise run ubdemo-repair-blog-ids-real-run` 会生成并回写。**已经有值的永远不要修改**，它决定了博客的公开 URL，改了等于让已发布的链接失效。删掉的博文，它的 `blog_id` 也不能再给别的博文用。

**本文链接**。新文件写 `[LINK_PLACE_HOLDER](LINK_PLACE_HOLDER)`，不要手填 URL。repair 会把它改写成 `https://<domain>/<prefix>/<blog_id>/index.html`（本仓库是 `https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/<blog_id>/index.html`）。已经是真实 URL 的也不要手改，域名或 prefix 变了重跑 repair 即可。

**作者**。默认填 `UbdemoAuthor`，除非用户另有指定。

**更新时间**。填当天日期，格式 `YYYY-MM-DD`。改一篇老博文时也要更新成当天。

**主题**。一到两句话。系列博文的主题抄 `_plan.md` 篇目总览表里那句，改了就两边一起改。

---

## 5. Data Model

Pydantic 模型定义在 `cookiecutter_pywf_unlisted_blog_demo/models.py`，parser 据此解析 README.md。每个字段都是 `DocField`，携带三态（`MISSING` / `INVALID` / `VALID`）：parser 永远成功、永远返回结果，由上层决定怎么处理。这就是 `ubdemo log` 能把每个字段的状态都打出来的原因。

---

## 6. 设计动因

- **`blog_id` 放 frontmatter**：程序可以快速提取，又不会出现在渲染后的页面上。
- **属性放 blockquote**：在 GitHub 上渲染成灰色引用块，人一眼能区分属性和正文；parser 按位置提取。
- **「本文链接」回写到源文件**：编辑已发布的博文时可以直接点开线上版本，不用记 URL。
- **Group 没有 `blog_id`**：它不参与构建，不会被发布。

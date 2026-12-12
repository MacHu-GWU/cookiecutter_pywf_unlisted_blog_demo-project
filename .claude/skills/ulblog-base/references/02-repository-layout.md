---
description: "blogs/ 下的三级目录结构（group / subgroup / blog）、每一层放什么、目录怎么起名、每个 subgroup 放多少篇，以及为什么整体要难枚举。新建 group、subgroup 或博客目录、起目录名、移动博文时读。"
---

# 仓库目录结构与命名

> 管辖范围：目录怎么摆、目录怎么起名、每一层放多少东西。README.md 内部的字段格式由下一份 reference（文档契约）管。为什么远端不保留这套结构见 [00-design.md](00-design.md) 第 4 节。

---

## 1. 三级结构

博客源文件存放在仓库的 `blogs/` 目录下，采用三级目录结构：

```
blogs/
└── <group>/
    ├── README.md                          # Group README，不参与构建
    └── <subgroup>/
        ├── README.md                      # SubGroup README，索引页，参与构建
        ├── _plan.md                       # 系列规划（可选），git-ignored，永不发布
        ├── <NN>-<slug>/
        │   └── README.md                  # Blog README，博文正文，参与构建
        └── <NN>-<slug>/
            └── README.md
```

每篇博客是一个独立目录，博客正文为目录中的 `README.md`。新博文直接写进 `blogs/<group>/<subgroup>/`，没有别的暂存目录。

仓库自带的示例内容在 `blogs/sample-group/sample-subgroup/01-markdown-rendering-showcase/`，写自己的内容之后可以删掉。

---

## 2. Group

Group 是最顶层的分类，纯粹为了本地文件组织方便而存在。

Group 的 `README.md` **不参与构建**，不会被转换为 HTML，也不会被发布。它只有 H1 和一段松散的描述。

**Group README 不应该索引它下面的全部 subgroup。** 如果它索引了，拿到一个 group 就等于看到了该分类下的全部内容，违反了「整体难枚举」的原则。

---

## 3. SubGroup

SubGroup 是一个博客系列，也是唯一提供合集页的一层。SubGroup 的 `README.md` 有自己的 `blog_id`，构建后发布为一个独立页面，页面里只列出本系列的博文。

**每个 subgroup 里的博客数量通常控制在 10 篇以内。** 这样即使某个 subgroup 的链接被分享出去，暴露的也只是一个小系列，而非整个博客库。要超出，理由写进 `_plan.md` 的「刻意偏离」。

---

## 4. 命名

- Group 和 subgroup 目录：只用小写字母、数字和 `-`，例如 `sample-group`。
- Blog 目录：`<NN>-<slug>`，`<NN>` 是两位序号，决定博文在系列里的排列顺序（`## 文章目录` 按目录名排序生成）；`<slug>` 是 H1 的英文 slug，只用小写字母、数字和连字符。例如 `01-markdown-rendering-showcase`。

上面是写作规范。代码只强制更宽的一条：目录名只含 `A-Z`、`a-z`、`0-9` 和 `-`，blog 目录以数字开头；不合规的目录不会被扫描到。

**目录名是 H1 标题的英文 slug**，改了 H1 就应该同步改目录名。

**目录名不进入公开 URL。** URL 只由 `blog_id` 决定，所以改目录名、调序号、在 subgroup 之间移动博文，都不会让已发布的链接失效。

---

## 5. 为什么整体要难枚举

上面 Group 不索引 subgroup、subgroup 控制在 10 篇以内，是同一个设计意图的两半：任何一条被分享出去的链接，都只应该暴露它所在的那个小范围，而不是整个博客库（核心规则见 [00-design.md](00-design.md) 第 1 节）。页面也都带 `noindex` 和 `no-referrer` 的 meta，由构建统一加，写作时不用管。

同一个意图也是「建议不要手写跨篇链接」的来源，见 [00-design.md](00-design.md) 第 9 节。

# 图片、代码附件与 HTML 附页

> 管辖范围：博客目录里除 `README.md` 之外的所有文件。README.md 本身的格式见 [02-document-contract.md](02-document-contract.md)。上传细节见 [13-publishing-to-r2.md](13-publishing-to-r2.md) 第 4 节，为什么构建不处理图片见 [00-design.md](00-design.md) 第 7 节。

---

## 1. 存放位置

博客的所有资源文件直接放在博客目录下，与 `README.md` 同级：

```
blogs/<group>/<subgroup>/<NN>-<slug>/
├── README.md
├── cover.png
├── architecture.svg
├── example.py
└── demo-viz.html
```

**不使用子目录**（如 `images/` 或 `assets/`），所有文件平铺存放。

---

## 2. 在 Markdown 里引用

用相对路径：

```markdown
![Architecture](architecture.svg)
```

构建时文件被复制到 `tmp/build/blogs/<blog_id>/`，发布后的 URL 是 `https://ubdemo-blogs.example.com/ubdemo-prefix/blogs/<blog_id>/architecture.svg`。本地和线上目录结构一致，所以相对引用两边都能走通。

---

## 3. 允许的扩展名

只有这些扩展名会被复制和上传：

- `.png` / `.jpg` / `.jpeg` / `.webp` / `.svg`：图片。
- `.py`：可下载的代码附件。
- `.html`：只有构建生成的 `index.html` 和第 4 节的 `*-viz.html` 附页。

另外，构建会把 `README.md`（去掉 H1 下的本地链接行）拷贝成 `index.md` 一起上传（给 AI 伴读和 raw 按钮用），这是唯一会发布的 `.md`。其他文件（`_plan.md`、别的 `.md` 草稿、`.DS_Store` 等）不会被复制，也不会被上传。白名单在 `cookiecutter_pywf_unlisted_blog_demo/constants.py` 的 `ALLOWED_PUBLIC_FILE_EXTS`，`index.md` 按文件名 `RAW_MD_FILENAME` 单独放行。

图片放进来之前就要压缩好，构建只是原样复制。**任何单个文件不得超过 5 MB**，这是 publisher 的硬上限（为了让 ETag 等于 MD5，只用单段上传）。

---

## 4. 手写 HTML 附页

有些博客需要挂几张独立的静态页：可视化、交互式自测、大幅路线图。这些东西 Markdown 表达不出来，只能手写 HTML 放在博客源目录里跟着一起发布。

**文件名必须以 `-viz.html` 结尾**，否则 builder 不会复制它，也就不会被上传：

```
blogs/<group>/<subgroup>/<NN>-<slug>/
├── README.md
├── demo-viz.html       ← 会被发布
└── preview.html        ← 不会被发布
```

只认这个后缀，等于把「要发布的附页」变成作者的一次显式声明，浏览器另存的快照、本地预览产物一律留在本地。builder 自己渲染的正文叫 `index.html`，永远不可能匹配这个后缀，所以附页不会覆盖正文。

在 `README.md` 里用相对路径引用：

```markdown
[交互演示](demo-viz.html)
```

示例见 `blogs/sample-group/sample-subgroup/01-markdown-rendering-showcase/demo-viz.html`。

### 附页的三条硬约束

- **单独打开也要自明，且只链回正文。** 别人可能只拿到某一张附页的链接，所以底部留一个回到 `index.html` 的相对链接，不要链到别的博文。
- **必须自包含。** CSS 和 JS 内联，不引用外部资源。
- **单个文件不超过 5 MB。**

---
blog_id: KiD5drreWe3gqKtd
---

# 示例文章一: Markdown 渲染特性一览

> - **主题**: 用一篇短文覆盖渲染器支持的所有 Markdown 特性, 构建之后打开就能目检排版.
> - **作者**: UbdemoAuthor
> - **更新时间**: 2026-11-29
> - **本文链接**: [https://pub-ceaf5cb1f87b4ecc9f494bc860cdc58f.r2.dev/blogs/KiD5drreWe3gqKtd/index.html](https://pub-ceaf5cb1f87b4ecc9f494bc860cdc58f.r2.dev/blogs/KiD5drreWe3gqKtd/index.html)

这是一篇示例文章. 它的目的只有一个: 把渲染器支持的特性都用一遍, 方便你在浏览器里检查构建结果. 文章顶部的目录只收录 H2 标题, 由渲染器自动生成.

## 1. 段落与行内格式

普通段落是最常用的形式. 行内可以使用 **粗体**, *斜体*, `行内代码`, 以及指向外部站点的链接, 例如 [CommonMark 规范](https://commonmark.org/). 页面带有 `no-referrer` 策略, 读者点开外链时, 对方看不到这篇文章的地址.

段内硬换行用行末两个空格,  
这一行紧跟在上一行之后.

### 本节小结

H3 不进入顶部目录, 只出现在正文里. 规范禁止使用 H4 及更深的标题.

---

## 2. 列表与引用

无序列表, 含一层嵌套 (嵌套项缩进 4 个空格):

- 第一项
- 第二项
    - 嵌套的子项
    - 另一个子项
- 第三项

有序列表:

1. 写好 README.md
2. 分配 blog_id
3. 构建并发布

引用块:

> 单篇文章拿到链接就能打开, 但拿到一个链接不能找到其他链接.
>
> > 引用块可以嵌套.

---

## 3. 图片

图片和 README.md 放在同一个目录, 用相对路径引用. 构建时图片原名复制到 `<blog_id>/` 目录, 所以页面里的相对路径不需要改写.

![发布流程示意图](architecture.svg)

同目录下名字以 `-viz.html` 结尾的手写页面也会一起发布, 例如 [这个附页](demo-viz.html).

---

## 4. 代码块与表格

带语言标签的代码块由 Pygments 做语法高亮, 带行号和复制按钮:

```python
from cookiecutter_pywf_unlisted_blog_demo.api import new_blog_id

print(new_blog_id())  # 16 个字符, 例如 KiD5drreWe3gqKtd
```

```bash
mise run ubdemo-build-real-run
```

```json
{"blog_id": "KiD5drreWe3gqKtd", "status": "VALID"}
```

没有语言标签的代码块按纯文本显示:

```
tmp/blogs/<blog_id>/index.html
```

表格:

| 页面层级 | 有 blog_id | 构建并发布 |
| :--- | :--- | :--- |
| group | 否 | 否 |
| subgroup | 是 | 是 |
| blog | 是 | 是 |

---

## 5. Mermaid 图

`mermaid` 代码块保留原文, 由浏览器端的 mermaid.js 渲染:

```mermaid
flowchart LR
    A["README.md"] --> B["repair-blog-ids"]
    B --> C["update-subgroup"]
    C --> D["build"]
    D --> E["publish 到 R2"]
```

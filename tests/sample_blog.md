---
blog_id: SampleBlog00000X
description: "这一段 YAML front matter 应当在渲染时被剥离."
author: "UbdemoAuthor"
created_at: "2026-05-14"
updated_at: "2026-05-14"
---

# 渲染管线 Feature 演示

> 正文开头的一段引用. TOC 应当出现在它之前, 紧跟 H1.

本文档用于演示 `cookiecutter_pywf_unlisted_blog_demo.renderer` 渲染管线支持的全部 markdown
feature. 它本身就是单元测试的 fixture, 跑测试时会被渲染成 HTML 写到
`tests/sample_blog_output.html` 供人工目检.

## 一、文本与基础结构

Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor
incididunt ut labore et dolore magna aliqua. 段内换行靠句末两个空格触发,  
比如这一行就紧跟在上一行后面, 中间不会出现额外的空行.

### 1.1 三级标题

三级标题不会出现在顶部 TOC 里, 只出现在正文.

#### 1.1.1 四级标题

四级标题也不在 TOC 里.

## 二、列表与引用

无序列表:

- 苹果 (Apple)
- 香蕉 (Banana)
  - 香蕉是水果
  - 而且是黄色的
- 西兰花 (Broccoli)

有序列表:

1. 写 markdown
2. 跑构建脚本
3. 上传到 R2

引用 blockquote:

> Lorem ipsum dolor sit amet.
> 这是引用块的第二行, 跟上一行同属一个 blockquote.
>
> > 这是嵌套的二级引用.

## 三、内部链接与图片

跳到 [代码块和表格](#四代码块和表格) 看下一节, 或回到 [文本与基础结构](#一文本与基础结构).

下面是一张内部引用的图片 (与本 md 同目录):

![示意图](sample_image.svg)

## 四、代码块和表格

带语法高亮的 Python:

```python
def greet(name: str) -> str:
    """Say hello."""
    return f"Hello, {name}!"


if __name__ == "__main__":
    print(greet("World"))
```

带语法高亮的 Bash:

```bash
mise run inst
mise run test
```

Markdown 表格:

| 列 A     | 列 B   | 列 C   |
|----------|--------|--------|
| Apple    | 红色   | 水果   |
| Banana   | 黄色   | 水果   |
| Broccoli | 绿色   | 蔬菜   |

## 五、Mermaid 图

下面是一个 mermaid 流程图, 由浏览器端 mermaid.js 渲染. 服务端不做处理:

```mermaid
graph TD
    A[博客作者] -->|写 markdown| B(README.md)
    B -->|构建脚本| C{有 blog_id?}
    C -->|有| D[渲染为 HTML]
    C -->|无| E[分配 blog_id]
    E --> D
    D --> F[(R2 bucket)]
```

## 六、结语

到这里所有 feature 都演示完了: H1–H4, TOC, 内部链接, 列表, 引用, 行内换行,
图片, 代码块语法高亮, 表格, mermaid 图. 这一节是 TOC 的最后一项.

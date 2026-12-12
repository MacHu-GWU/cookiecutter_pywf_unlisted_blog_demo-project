# Mermaid 图

> 管辖范围：收工前必须跑的校验、常见失败原因、版本。什么时候该画图见 [04-writing-style.md](04-writing-style.md) 第 4 节。

---

## 1. 保持简单

一张图只讲一件事。能画成一条线就画成一条线，避免交叉汇流、避免一张图塞十几个节点。全系列尽量用同一种画法，前几篇一种风格、后几篇另一种，比没有图更乱。

---

## 2. 必须过语法校验

**任何时候你在 `.md` 文件里写了或改了 mermaid 块，收工之前必须跑：**

```bash
mise run ulblog-check-mermaid
```

也可以只查一个目录或文件：

```bash
mise run ulblog-check-mermaid blogs/<group>/<subgroup>/<NN>-<slug>
```

退出码 0 表示全部通过，非 0 表示有块解析失败。失败会打印成 `path/to/README.md:42` 加上 parser 的原始报错。

**永远不要发布没跑过这个的图。** 语法错的 mermaid 不会优雅降级：浏览器里直接显示一个错误框，比没有图更糟，而且在 markdown 源码里完全看不出来。

它跑的是真正的 Mermaid parser（`.mise/mermaid/validate.mjs`，不开浏览器），能抓出拼写错误、畸形的边、不存在的形状名。它对风格一个字都不说。

**最常见的失败原因：标签里的圆括号和方括号。** 带这些字符的标签要用双引号包起来，例如 `A["读取 (raw) 数据"]`。

---

## 3. 版本

页面在浏览器里用 CDN 上的 mermaid.js 11 绘制，校验用的也是 mise 装的 mermaid 11，所以 v11 的语法（包括 `A@{ shape: stadium, label: "标题" }`）可以直接用。只有含 mermaid 块的页面才加载 mermaid.js。

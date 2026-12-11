---
name: ulblog-plan
description: 规划一个博客系列。在 blogs/<group>/<subgroup>/ 下建目录、写 _plan.md 系列规划文件和 SubGroup 索引页。当用户要开一个新系列、给已有系列补规划、或重新排篇目时使用。触发词例如「开一个新系列」「规划一下这个系列写什么」「这个 subgroup 要写哪些篇」。
argument-hint: "[系列主题，或 <group>/<subgroup> 路径]"
allowed-tools:
  - Read
  - Write
  - Edit
  - Glob
  - Grep
  - AskUserQuestion
  - Skill
  - Bash(.venv/bin/ulblog list *)
  - Bash(.venv/bin/ulblog init *)
  - Bash(.venv/bin/ulblog check *)
  - Bash(mkdir -p blogs/*)
---

# 规划一个博客系列

**前置加载：** 先加载 `/ulblog-blog-standard`，重点读 [07-series-plan.md](../ulblog-blog-standard/references/07-series-plan.md)（产物的形状）和 [01-repository-layout.md](../ulblog-blog-standard/references/01-repository-layout.md)（目录与命名）。**本文只讲流程，判据回 ulblog-blog-standard。**

目标：`$ARGUMENTS`。没给就先问用户想做哪个系列，不要猜。

---

## 0. 互动模式：出选择题，不要开放提问

**这是本 skill 的默认体裁，整个流程都按它走。**

规划阶段作者脑子里通常是模糊的。开放题（「你想写什么？」「读者是谁？」）等于让他从零组织语言。选择题把**回忆**变成**辨认**，选项本身也在告诉他这件事有哪些维度可选。

- **能出选择题的地方一律出选择题。** `AskUserQuestion` 一次最多四题、每题二到四个选项，维度多就连着开几轮。
- **每个选项是一个可以直接执行的具体方案，不是形容词。** description 里写清**选了之后篇目会长成什么样**。「更偏实战」是废话，「八篇里有五篇是可复现的操作流程，每篇带一段真实代码」才是选项。
- **把你的判断放第一个选项并标 `(推荐)`**，理由写进 description。
- **敢猜。** 选项写得具体、有主张，猜错了成本极低，因为下面这条。

**`AskUserQuestion` 永远自动带一个 "Other" 自由输入项。** 所以：

- 不要为了「让作者能说点别的」就改用开放提问。
- 不要在选项里塞「其他 / 都不是 / 我再想想」。
- 作者走了 Other，**把他的输入吸收进去，重新出一轮选择题**。

唯一该用纯文本问的时机：**第 4 步落地之前**，问一句「还有什么我没问到的」，然后停下等回话。

---

## 1. 摸清现状

```bash
.venv/bin/ulblog list subgroups
```

两件事：这个系列该落哪个 group，以及**有没有已存在的系列跟它重叠**。重叠了先跟用户说清楚，是合进去还是另起一个。

目标 subgroup 已经存在且有 `_plan.md`，这次是「补规划」或「重排篇目」，先读它和已有博文。

---

## 2. 先定四件事，定不下来不要列篇目

四件事就是 `_plan.md` 第一个 H2 的内容：

1. **一句话定位**：这个系列在回答读者的哪个问题。
2. **读者**：具体人群加上他们的处境，读完能干什么。
3. **系列类型**：罗列型 / 递进型 / 混合型，判据是 [09-series-revision.md](../ulblog-blog-standard/references/09-series-revision.md) 1.1。
4. **排序判据**：由易到难 / 由高频到低频 / 概念依赖，**选一条并贯彻**。

**类型和排序判据不能留空。** 它们是后面所有判断的尺子，也是统稿时的基准。

**这四件事正好凑一轮 `AskUserQuestion`。**

- **定位**：给两三个不同的切入角度，不是两三个措辞。
- **读者**：给具体人群加处境，比「初学者」有用得多。
- **系列类型**：description 写清选了之后承上启下要不要写、增删一篇的成本。
- **排序判据**：description 写清选了之后第一篇会是哪一篇。

---

## 3. 列篇目

**这一步也是选择题，不是「我列一版你来改」。**

**第一轮：篇目方案二选一或三选一。** 按第 2 步定的判据，各出一套**完整的**篇目方案，每套的选法真的不同。description 写清这套有几篇、第一篇和最后一篇是什么。

**第二轮：拿骨架里真正拿不准的地方出题。** 典型的有：某两篇要不要合成一篇；某个话题放第几篇；某一篇写多深（用「会不会出现代码」「会不会出现具体数字」这种能验证的差别区分档位）。超过四个就再开一轮。

骨架定稿后出总览表（序号 / slug / H1 标题 / description / 状态），全部状态填 `待写`。

三条硬约束：

- **篇数控制在 10 篇以内。** 要超必须有理由，写进「刻意偏离」。见 [01-repository-layout.md](../ulblog-blog-standard/references/01-repository-layout.md) 第 3 节。
- **H1 现在就要合规**（只允许逗号和冒号），见 [03-heading.md](../ulblog-blog-standard/references/03-heading.md)。
- **把所有 `description` 竖着读一遍**，查重复和断层。

总览表定稿后写分篇规划，**不必一次写满**。「讲述顺序」写逻辑不写骨架，颗粒度见 [07-series-plan.md](../ulblog-blog-standard/references/07-series-plan.md) 第 4 节。

---

## 4. 落地

Group README 不存在时（这个 group 的第一个系列）先建：

```bash
.venv/bin/ulblog init group blogs/<group>
```

**Group README 不要索引下级 subgroup**，理由见 [01-repository-layout.md](../ulblog-blog-standard/references/01-repository-layout.md) 第 2 节。

再建 subgroup（已存在就跳过）：

```bash
.venv/bin/ulblog init subgroup blogs/<group>/<subgroup> --description="<一两句话: 这个系列讲什么>"
```

它写出完整的 YAML front matter（`blog_id`、`description`、`created_at`、`updated_at`），不需要 domain / prefix。

然后：

- 写 `blogs/<group>/<subgroup>/_plan.md`，模板照抄 [07-series-plan.md](../ulblog-blog-standard/references/07-series-plan.md) 第 3 节。它是 git-ignored 的本地文件。
- 补 SubGroup README：H1 改成系列名；front matter 的 `description` 没在 init 时给的话现在填上（不能留 `""`）；正文拿 H2 #1 的定位改写成给读者看的介绍（**不要直接复制**）。不要手写「让 AI 带你读完这个系列」之类的引导或链接，构建会在页面上加 AI 伴读。`## 文章目录` 留着让工具填，保持最后一个 section。

---

## 5. 收尾

- **不要创建空的博客目录。** slug 还可能变，没有 README.md 的目录会让 `ulblog check blogs` 报错。目录等写那一篇时才建。
- **不要跑 update-subgroup。** 一篇都还没写，跑了没意义。
- 告诉用户下一步：`/ulblog-write <group>/<subgroup>` 开始写第一篇；高频写这个系列的话，可以用 `/ulblog-init-sg <group>/<subgroup>` 生成专属指针 skill。

## 不做的事

- 不写正文。写是 `/ulblog-write` 的活。
- 不改已经写好的博文。那是 `/ulblog-revise` 的活。
- 重排已有系列的篇目时，**不要直接改目录名**，先把方案给用户看。改序号会连带改目录名，不影响已发布 URL（URL 走 `blog_id`），但要让用户知道动了哪些。

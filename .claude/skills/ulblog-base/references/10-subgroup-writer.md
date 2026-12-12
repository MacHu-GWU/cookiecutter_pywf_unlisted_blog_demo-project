---
description: "在固定 subgroup 目录下写系列博文时的上下文加载契约（全量读 _plan.md、SubGroup README 和同系列已有博文，对齐与回写），以及 /ulblog-sg-<subgroup> 指针 skill 只做目录指针、零业务内容的铁律。在某个 subgroup 里续写或生成指针 skill 时读。"
---

# Subgroup 写作上下文与指针 skill

> 管辖范围：在固定 subgroup 目录（`blogs/<group>/<subgroup>`）下写系列博文时的上下文加载契约，以及为某个 subgroup 生成的 `/ulblog-sg-<subgroup>` 指针 skill 的设计原则。生成器是 `/ulblog-init-sg`。

---

## 1. 本质：规范 + 写作流程 + 固定目录

在一个 subgroup 里续写新篇、补写中间篇或修改已有篇目，本质上是三件事的叠加：

1. **遵循 `ulblog-base`**（文档契约、标题层级、写作风格、收工检查清单）；
2. **执行 `/ulblog-write-blog` 的写作流程**（读已有文章 → 头脑风暴定角度与骨架 → 落稿 → 校验）；
3. **把上下文锁定到 `blogs/<group>/<subgroup>`**：确定性地读入这个目录下的规划与全部已有博文，而不是在全库里挑文章。

为了不用每次都手动说「去读这个目录下的所有文章和规划」，可以为高频写作的 subgroup 生成一个指针 skill `ulblog-sg-<subgroup>`。

---

## 2. 指针 skill 的铁律：只做目录指针，零业务内容

- **不写任何与该 subgroup 具体话题、篇目列表、读者画像或业务判断相关的文字。**
- 它的唯一职责是声明前置加载哪些 skill，并把工作目录指向 `blogs/<group>/<subgroup>`。
- **为什么：** `_plan.md` 会迭代、篇目会增删、术语会演进。写进 skill 的内容几天后就会和目录里的真实内容漂移；只做指针，skill 创建后就**永远不需要修改**。

指针 skill 只放在 `.claude/skills/ulblog-sg-<subgroup>/SKILL.md`。

---

## 3. 锁定目录后的上下文契约

动笔前，对 `blogs/<group>/<subgroup>` 做下面几件事。

### 3.1 全量读取该目录

1. **系列级工作文件（若存在）**：`_plan.md`（结构见 [09-series-plan.md](09-series-plan.md)），掌握定位、读者、篇目总览、各篇讲述顺序和第 4 节的术语表、统稿结论、刻意偏离。目录下的其他 `_*.md` 笔记一并读。
2. **SubGroup 索引页**：`README.md`，了解系列对外介绍和已登记的文章目录。
3. **同系列全部已有博文** `<NN>-<slug>/README.md`：
    - 10 篇以内，**全部通读**，记下每篇的核心论点、用过的例子、承上启下方式与口吻。
    - 超过 10 篇，先读全部篇目的 front matter（`description`）与 H1/H2 骨架，再精读与本篇相邻的前后两三篇及强相关篇目。

### 3.2 对齐与回写

1. **承上启下与去重**：前序篇目讲透的概念和用过的例子，新篇点名承接，不重复科普；术语与读者水位与已有篇目对齐。
2. **确定序号与目录名**：按 `_plan.md` 篇目总览表，或现有最大序号顺延。
3. **回写 `_plan.md`**：落稿并通过 [08-checklist.md](08-checklist.md) 后，若有 `_plan.md`，把本篇状态改为 `已写`，新增的系列级术语补进术语表。

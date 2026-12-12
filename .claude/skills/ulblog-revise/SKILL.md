---
name: ulblog-revise
description: "统稿。以 subgroup 为单位，把一个系列的全部博文合起来看做一次精修，从骨架、一致性、措辞三轮诊断，先跟作者敲定分寸再出方案，批准后才动手。当用户说统稿、通读评审、审一遍这个系列时使用。触发词例如「统稿」「这个系列写完了帮我通读一遍」「审一遍这个 subgroup」。"
argument-hint: "<group>/<subgroup>"
allowed-tools:
  - Read
  - Write
  - Edit
  - Glob
  - Grep
  - AskUserQuestion
  - Skill
  - Bash(.venv/bin/ulblog list *)
  - Bash(.venv/bin/ulblog log *)
  - Bash(.venv/bin/ulblog check *)
  - Bash(mise run ulblog-check-*)
  - Bash(.venv/bin/ulblog repair-blog-ids*)
  - Bash(mise exec -- .venv/bin/ulblog update-subgroup*)
  - Bash(mise run ulblog-build-real-run)
---

# 统稿

先读 [../ulblog-base/SKILL.md](../ulblog-base/SKILL.md)，然后读：

- [../ulblog-base/references/11-series-revision.md](../ulblog-base/references/11-series-revision.md)：**通读**，三轮工序和全部判据。
- [../ulblog-base/references/09-series-plan.md](../ulblog-base/references/09-series-plan.md)：`_plan.md` 的结构，系列类型与读者水位这两把尺子（第 5 节）。
- [../ulblog-base/references/12-revision-dimensions.md](../ulblog-base/references/12-revision-dimensions.md)：跟作者敲定分寸时的维度候选池。
- [../ulblog-base/references/08-checklist.md](../ulblog-base/references/08-checklist.md)：收工时逐篇过。

**那几份 reference 是全部判据，本文只讲流程。**

目标 subgroup：`$ARGUMENTS`。没给就问用户要，不要猜。

---

## 1. 什么时候用它

**中间那些篇都写完、还没收尾的时候。** 有一批问题只有通读全系列才看得见：术语前后叫法不一、水位忽深忽浅、篇目一多读者走丢、后半程忘了前半程的核心判断。这些都是**成批出现**的，所以要一次性诊断、一次性改。

系列还在写第二三篇的时候不要用。

---

## 2. 流程

六步，顺序不能乱，尤其第 4 步的提问必须在第 5 步的方案之前。

1. **摸底**：读 `_plan.md`（没有也行，那就以正文为准，并在收尾时建一份）、SubGroup README、全部已写的单篇。
2. **建篇目表**：见下面的命令。
3. **三轮诊断**：先按 `09-series-plan` 第 5 节定下系列类型和读者水位，再按 `11-series-revision` 第 1、2、3 节走，**每一条都要带证据**。
4. **敲定分寸**：见第 3 节。
5. **出方案，等批准**：见第 4 节。
6. **执行 + 收尾**：见第 5 节。

摸底时先建一张表：

```bash
cd blogs/<group>/<subgroup>
for d in [0-9]*/; do
  echo "$d | $(grep -m1 '^blog_id:' "$d/README.md" | awk '{print $2}') | $(grep -m1 '^# ' "$d/README.md")"
done
```

三样东西：篇目总数、每篇的 `blog_id`、每篇的实际 H1。**拿实际 H1 跟 `_plan.md` 总览表对一遍**，对不上说明规划和正文已经漂了，先报给用户，让他定以哪边为准。

**证据的形状是：哪个文件、哪一行、现在写的是什么。** 没有证据的判断不要写进诊断。

---

## 3. 跟作者敲定分寸

**核心原则：先诊断再提问，只问你真的发现了张力的那几处。**

候选池在 `12-revision-dimensions`。**那是候选池不是问卷。** 找出三到五个这个系列真的存在取舍的地方，每一个带上正文里的具体证据，然后才问。

- 反面例子：「你希望语言风格更口语还是更书面？」用户只能凭感觉答。
- 正面例子：「第 3 篇给了三处可换算的数字，第 5 到 8 篇几乎全是定性描述。你希望定量密度统一到哪一档？」

机制：用 `AskUserQuestion`，一次最多四题。每个选项写清**选了之后会发生什么改动**。把你的判断放第一个选项标 `(推荐)`。超过四个维度就分两轮。

**选择题走完必须再留一道开放题**，用纯文本问，然后停下来等回话：

> 以上是我发现的取舍点。还有没有你心里有数但我没问到的？比如某一篇你自己就不满意，或者某个说法你后来改主意了。

---

## 4. 出方案

分批，让用户能**挑着批**。每批标清：改什么、影响几个文件、有没有风险。

| 批次 | 内容 | 风险 |
| :--- | :--- | :--- |
| A | 格式与机械修正：标点、骨架位置、front matter（`description` 与 `_plan.md` 对齐、`updated_at`） | 无 |
| B | 术语统一、补首次出场的解释、补定量锚点 | 低，多为增量 |
| C | 可读性元素与去 AI 味 | 低，但量大 |
| D | 承上启下、长程回指 | 中，动多篇首尾 |
| E | 篇目顺序调整 | 中，改目录名，不影响已发布 URL |
| F | **拆分与合并** | **高，合并会让已发布 URL 失效** |

每条写成「现在是什么 → 改成什么 → 为什么」。F 批必须单独确认，见 `11-series-revision` 1.2。

**给完方案就停下等批准，不要顺手开始改。**

---

## 5. 执行与收尾

**机械的用脚本，判断性的手改。** 脚本跑完**必须把改动过的行全部打出来复查**，正则替换一定会制造出读不通的句子。

**一次只做一个方向。** 改的过程中发现新的不一致，**记下来不要扩大范围**，攒到最后一起报。

收尾按 `11-series-revision` 第 4 节走。动过篇目、顺序或 H1 时跑构建（只改本地文件，agent 可以直接跑）：

```bash
mise run ulblog-build-real-run
```

它依次跑 repair-blog-ids → update-subgroup → check-all → build，任何一步失败就停，把报错列给用户。跑完请用户 `git diff blogs` 复查。

正文有实质改动的每一篇，front matter 的 `updated_at` 改成当天。

**以及回写 `_plan.md`。** 术语表、这次定的读者水位、排序判据、没改完的待办，全部落进第四个 H2。

合并或删除过博文的，提醒用户：bucket 里旧对象还在，要清理走 `/ulblog-cloud-maintain` 的清理孤儿（real-run 由用户自己跑）。想下线但保留源文件的博文，在 front matter 加 `draft: true`，不要删 `blog_id`。

最后告诉用户两件事：**改了什么**，以及**接着写新篇目时要注意什么**。

## 硬约束

- **没有批准不要批量改正文。**
- **不要改任何已有的 `blog_id` 和 `created_at`，不要手改 `## 文章目录`，不要在正文里手写 AI 伴读链接或元信息。**
- **合并博文会让已发布 URL 失效**，只在系列未发布或用户明确接受的前提下做。
- 跨篇链接是建议不是规则：作者有意加的保留，不要统一删。
- **`_plan.md` 刻意偏离里写了「正文不改」的系列只做第一轮。**
- 不跑任何发布到 R2 的命令。要发布，交给 `/ulblog-cloud-maintain`。

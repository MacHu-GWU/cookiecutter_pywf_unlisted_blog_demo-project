---
description: "从源文件到线上的整条流水线：source → build（repair → update-subgroup → check-all → build）→ deploy → delete-orphans，dry-run / real-run 约定，为什么 build 和 deploy 分开，tmp/build/ 与构建清单及每一条拒绝条件，agent 能跑和不能跑的命令，配置从哪来、为什么没有 .env，固定接口与 seed 值，以及从零到上线的最短路径。跑任何 ulblog 任务之前读。"
---

# 流水线：从源文件到线上

> 管辖范围：一篇博文从 `blogs/` 里的源文件走到 R2 上的每一步，每一步改什么、谁可以跑、什么时候会被拒绝，以及配置从哪来。为什么要有这些步骤见 [00-design.md](00-design.md)。每个命令和 flag 的完整参考、R2 的一次性配置和上传细节，在本 skill 编号 13、14 的两份 reference 里。

---

## 1. 生命周期

| 阶段 | 做什么 | 改什么 | 对应任务 |
| :--- | :--- | :--- | :--- |
| 源文件 | 作者在 `blogs/<group>/<subgroup>/<NN>-<slug>/README.md` 里写 | `blogs/` | 无，手写或 `ulblog init` |
| 构建 | repair-blog-ids → update-subgroup → check-all → build | 本地：`blogs/` 下的 README、`tmp/build/`、`ulblog-search` 的 `llms.txt` | `ulblog-build[-real-run]` |
| 部署 | 把构建产物上传到 R2，只上传、从不删除 | R2 bucket | `ulblog-deploy[-real-run]` |
| 清理孤儿 | 删掉 bucket 里本地已经不产出的对象 | R2 bucket，**删除** | `ulblog-delete-orphans[-real-run]` |

每一阶段只做自己那件事，后一阶段从不顺手替前一阶段干活。

---

## 2. dry-run 与 real-run

所有命令都通过 [mise](https://mise.jdx.dev/) 跑。每个会改本地文件或 bucket 的操作都有两种形式：

- **短名字是 dry-run**：`mise run ulblog-build`、`mise run ulblog-deploy`、`mise run ulblog-delete-orphans`，只报告会发生什么，什么都不写。
- **带 `-real-run` 的才真正动手**：`mise run ulblog-build-real-run` 等。危险的那个形式故意更难打。

CLI 上同理：`ulblog repair-blog-ids`、`update-subgroup`、`build`、`publish`、`delete-orphans` 默认 dry-run，加 `--real-run` 才写。

**例外：`ulblog init` 没有 dry-run。** 它只新建一份还不存在的 README，已有 README 时报错退出、绝不覆盖，所以不需要预演。`new-blog-id`、`new-search-slug`、`is-valid-blog-id`、`build-blog-url`、`list`、`check`、`log` 不写任何文件，也没有这个区分。

---

## 3. 构建

`mise run ulblog-build-real-run` 是部署前本地的全部工作，四步依次跑，任何一步失败就停：

1. **`repair-blog-ids`**：给 MISSING 的 `blog_id` 补一个新值（草稿也补）；VALID 的不动；遇到 INVALID 或重复的 `blog_id` 拒绝执行（退出码 2），一个文件都不写，理由见 [00-design.md](00-design.md) 第 6 节。
2. **`update-subgroup`**：按目录名顺序重写每个 SubGroup README 的 `## 文章目录`，供本地阅读。必须在第 1 步之后：`blog_id` 还是空的博文不会进目录。
3. **`check-all`**：校验 group、subgroup、blog 三级 README，包括日期规则。没过就停在这里，不构建。
4. **`build`**：清空 `tmp/build/blogs/`，为每个 `blog_id` VALID 且不是草稿的 subgroup 和博文写一个 `tmp/build/blogs/<blog_id>/`（`index.html`、`index.md`、资源文件）；有 mermaid 图时写共享的 `_vendor/mermaid@<版本号>/mermaid.min.js`；配置了搜索页 slug 时写搜索页；刷新每份 README 的本地链接行；写 `llms.txt` / `llms-full.txt`；最后写构建清单（第 6 节）。

dry-run 形式 `mise run ulblog-build` 依次跑前两步和 build 的 dry-run，再跑 check-all，只报告会补哪些 `blog_id`、刷新哪些目录、渲染哪些页。

构建之后用 `git diff blogs` 复查工具回写的 `blog_id`、`## 文章目录` 和本地链接行，再提交。`blog_id` 那一行有变化时尤其要看一眼，理由见 [00-design.md](00-design.md) 第 6 节。

**所有本地构建产物都在 `tmp/build/` 下**：`tmp/build/blogs/` 是 bucket prefix 的本地镜像（打开任意 `index.html` 就能预览），`tmp/build/blogs-manifest.json` 是构建清单。整个 `tmp/build/` 随时可以删，下次构建会重建。

`llms.txt` / `llms-full.txt` 也由构建写，但写进 `.claude/skills/ulblog-search/`，不在 `tmp/build/` 下。它们列出了全部文章，所以只留在本地（已 git-ignore），从不发布，也不要手改。

---

## 4. 部署，以及为什么 build 和 deploy 分开

`mise run ulblog-deploy-real-run` 把 `tmp/build/blogs/` 上传到 R2，**它自己从不构建**。构建不是最新的，它拒绝执行（第 6 节），而不是替你先构建一遍。

这是用户明确定下的：曾经的「deploy 前自动 build」被否决，用户的原话是「动作太快了，deploy 就 deploy，build 就 build」。每个任务只做一件事，部署就永远不会顺手改写本地的 README（补 `blog_id`、重写文章目录、刷新本地链接行），本地文件的每一次改动都来自一次有意识的构建，能在 `git diff` 里复查。

想两步连着跑，用 `mise run ulblog-all-real-run`：它只是依次跑 `ulblog-build-real-run` 和 `ulblog-deploy-real-run`，别的什么都不做；构建的检查没过就停下，不碰 R2。它**没有 dry-run 形式**：部署的 dry-run 要拿一份真实的构建去和 bucket 比对，构建没真跑过就没东西可比。

部署的 dry-run 也要读 bucket 才能比对，所以同样需要凭证。

---

## 5. 清理孤儿

删掉一篇博文、替换一张图片、把一篇改成 `draft: true`、换了搜索页 slug 之后，旧对象还留在 bucket 里。`delete-orphans` 列出 prefix 下所有在最新构建里没有对应的对象，real-run 时删除它们。它从不自动跑，部署也从不删除任何东西。

标准顺序永远是：先 `mise run ulblog-build-real-run`，再跑 `mise run ulblog-delete-orphans`（dry-run），逐条确认报告里的对象确实要删，最后由用户自己跑 real-run。删除的安全保险见第 6 节，具体操作在本 skill 编号 13 的 reference 里。

**下线一篇但保留源文件**：在 front matter 加 `draft: true`，重新构建，再清理孤儿。

---

## 6. 构建清单与拒绝条件

real-run 的 build 在输出目录**旁边**（不在里面）写 `tmp/build/blogs-manifest.json`，记下：

- **源文件指纹**：构建读过的每个文件（每份 README 和每个可拷贝的资源文件）的相对路径、大小和 mtime。`_plan.md` 和其他只在本地的文件不算，改它们不会让构建过期。
- 构建时用的 **domain 和 prefix**。
- 被**跳过**的页面（没有 VALID 的 `blog_id`）和**草稿**。
- 搜索页 slug 的 **SHA-256**，没有搜索页时为空。slug 本身从不写进清单。
- 构建写出的**每一个文件**：相对路径、源 README 路径、`blog_id`、MD5、大小。构建的 worker 写文件的同时算好 MD5，部署直接拿这些 MD5 和 R2 的 ETag 比对，不再重读产物。

**为什么用 stat / mtime 而不是内容哈希。** 它是最便宜的信号，而且永远不会错在危险的方向：内容变了的文件 mtime 一定变；反过来，一次 `touch` 或没有实际改动的 `git checkout` 只是让你多构建一次。只调 `stat`、不读文件，大仓库上也只要几毫秒。

**部署和清理孤儿都在以下情况拒绝执行**（退出码 2，报错以 🚨 开头，提示先跑 `mise run ulblog-build-real-run`）：

- 没有构建清单（产物不是一次 real-run 构建出来的）。
- 清单里的 domain 或 prefix 和当前配置不同。
- 清单里的搜索页 slug 和当前配置不同：现在设了 slug 但构建时没有、构建时有但现在没设、或者 slug 换过。
- 构建之后 `blogs/` 下的 README 或资源文件被加、删或改过。

**部署另外拒绝：** 构建之后又往 `tmp/build/blogs/` 里加了或删了文件，产物和清单对不上。

**清理孤儿另外拒绝：**

- `tmp/build/blogs/` 里一个 `index.html` 都没有。否则远端每个对象看起来都是孤儿，一次就会清空 bucket。
- 最近一次构建跳过了页面（例如 `blog_id` 不合法）。那些页面在 R2 上的对象会被误判为孤儿。
- 某个孤儿的 `blog_id` 还出现在一个非草稿 README 的原文里（front matter、本地链接行或文章目录）。要有意下线一篇，就给它加 `draft: true` 再重新构建。

被拒绝时不要绕过，按提示重新构建再重试。这些保险不能放松。

---

## 7. agent 能跑什么

这一条在整个 skill 家族里只有一种说法：

- **agent 可以直接跑**：所有只读命令（`list`、`check`、`log`、`stats`、`new-blog-id`、`new-search-slug`、`is-valid-blog-id`、`build-blog-url`）；所有 dry-run，包括要读 bucket 的 `mise run ulblog-deploy` 和 `mise run ulblog-delete-orphans`；`mise run ulblog-build-real-run`；CLI 的本地 real-run 单步（`repair-blog-ids --real-run`、`update-subgroup --real-run`、`build --real-run`）；`ulblog init`。它们都只改本地文件，改动能用 `git diff` 复查。某个 invoker skill 可以作为自己的交互方式在跑之前先问用户一句，那是它自己的体验设计，不是这里的规则。
- **agent 永远不跑**：`mise run ulblog-deploy-real-run`、`mise run ulblog-all-real-run`、`mise run ulblog-delete-orphans-real-run`，以及 CLI 的 `publish --real-run`、`delete-orphans --real-run`。它们写 R2。即使用户说「你直接跑」，也只跑对应的 dry-run、把报告给用户看、把 real-run 命令原样打印出来，由用户在自己的终端执行。

---

## 8. 配置从哪来

全部配置都在 `mise.toml` 的 `[env]` 配置区，个人的或不该进仓库的值放在 git-ignore 的 `mise.local.toml` 里（mise 自动合并两者）。凭证用 home-secret-toml 的 `hst` CLI 从 `$HOME/home_secret.toml` 读取。

| 变量 | 写在哪 | 说明 |
| :--- | :--- | :--- |
| `ULBLOG_R2_BUCKET_NAME` | `mise.toml` | bucket 名 |
| `ULBLOG_R2_DOMAIN_NAME` | `mise.toml` | `r2.dev` 主机名或自定义域名 |
| `ULBLOG_R2_PREFIX_NAME` | `mise.toml` | key 前缀，同时是公开路径 |
| `ULBLOG_R2_ACCESS_KEY` | `mise.toml`，值由 `hst get <key path>` 读出 | 凭证 |
| `ULBLOG_R2_SECRET_KEY` | 同上 | 凭证 |
| `ULBLOG_R2_ENDPOINT` | 同上 | `https://<account_id>.r2.cloudflarestorage.com` |
| `ULBLOG_SEARCH_SLUG` | `mise.local.toml`，**永远不写进 `mise.toml`** | 可选，私人搜索页的 slug；不设就没有搜索页 |
| `ULBLOG_GITHUB_REPO_URL` | `mise.toml` 或 `mise.local.toml` | 可选，搜索页里源文件路径链到 GitHub |

**为什么没有 `.env` 文件**：只有一种配置机制，不会出现两处配置互相覆盖、不知道哪个生效；凭证只在运行时由 `hst` 读出，从不以明文落在仓库目录树里；mise 给每个任务都加载同一份环境，`mise run` 和 `mise exec --` 看到的配置永远一致。

这些变量只在 mise 环境里存在，所以要用配置的命令必须用 `mise run <task>` 或 `mise exec -- .venv/bin/ulblog ...`。缺值的命令会报出缺的变量名并退出（退出码 1）。`--domain`、`--prefix`、`--bucket` 可以按命令覆盖；凭证没有命令行参数，所以从不出现在命令行上。

**永远不要打印 `ULBLOG_R2_ACCESS_KEY`、`ULBLOG_R2_SECRET_KEY`、`ULBLOG_R2_ENDPOINT` 和 `ULBLOG_SEARCH_SLUG` 的值，也永远不要读 `$HOME/home_secret.toml` 或 `mise.local.toml`。**

---

## 9. 固定接口与 seed 值

这个仓库是一个模板（cookiecutter）的种子，两类名字要分清：

- **固定接口**：CLI 名 `ulblog`，任务和 skill 前缀 `ulblog-`，环境变量前缀 `ULBLOG_`。它们在每个由模板生成的仓库里都一模一样，这样 skill、mise 任务和手上的肌肉记忆在仓库之间直接通用。它们**不是**模板参数。
- **seed 值**：bucket 名、域名、prefix、默认作者、站点标题。本仓库里写的是演示用的值（`ubdemo-` 开头的那一批，默认作者 `UbdemoAuthor`），它们是将来的模板参数，每个生成的仓库各填各的。

两者不要混：seed 值里永远不出现 `ulblog`。

---

## 10. 从零到上线的最短路径

1. **安装**：`mise run inst`。它建 `.venv/`，把 `ulblog` CLI 装进 `.venv/bin/`。仓库自带一篇示例 `blogs/sample-group/sample-subgroup/01-markdown-rendering-showcase/`，用到了渲染器支持的每一个特性，构建它是看页面长什么样最快的办法。
2. **第一篇**：用 CLI 建目录和 README，subgroup 和 blog 会直接生成新的 `blog_id`，日期填今天：

    ```bash
    .venv/bin/ulblog init group blogs/my-group
    .venv/bin/ulblog init subgroup blogs/my-group/my-series --description="这个系列讲什么."
    .venv/bin/ulblog init blog blogs/my-group/my-series/01-my-first-post --description="这篇讲什么."
    ```

    改 H1，写正文。还没写完、不想发布的，在 front matter 加 `draft: true`。
3. **构建与预览**：`mise run ulblog-build`（dry-run）看一眼，再 `mise run ulblog-build-real-run`；动过 mermaid 块就跑 `mise run ulblog-check-mermaid`。在浏览器里打开 `tmp/build/blogs/<blog_id>/index.html` 检查，`git diff blogs` 复查后提交。
4. **第一次上线前**：做完 R2 的一次性配置（本 skill 编号 13 的 reference 第 1 节）。
5. **上线**：`mise run ulblog-deploy`（dry-run，看会上传哪些对象），然后用户自己跑 `mise run ulblog-deploy-real-run`。
6. **之后**：删文章、换图、下线一篇后，按第 5 节清理孤儿。

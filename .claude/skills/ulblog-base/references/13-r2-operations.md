---
description: "R2 上的具体操作：一次性的 Cloudflare 与 mise.toml 配置、prefix 即 URL 路径及改域名或 prefix 的后果、上传怎么比对与并发、上传日志和汇总的格式、清理孤儿的做法、私人搜索页的启用、用法、搜索规则与换 slug、可选的 X-Robots-Tag 响应头规则、给脚本的输出开关。第一次配置 R2、部署、清理孤儿或启用搜索页时读。"
---

# R2 运维

> 管辖范围：和 Cloudflare R2 打交道的具体操作。为什么选 R2、两个刻意的例外为什么存在，见 [00-design.md](00-design.md)；流水线、构建清单和每一条拒绝条件、agent 能跑什么，见 [01-pipeline.md](01-pipeline.md)；资源文件的白名单和 5 MB 上限，见 [05-assets.md](05-assets.md)。publisher 的实现细节见 `maintain-cookiecutter_pywf_unlisted_blog_demo-base`。
>
> 本文里所有写 R2 的 real-run，agent 都不跑，只把命令打印给用户（[01-pipeline.md](01-pipeline.md) 第 7 节）。

---

## 1. 一次性配置

1. **建 bucket 并公开。** 在 Cloudflare 控制台建 bucket，到它的 **Settings** 里二选一：
    - **Public Development URL**（`r2.dev`）：开启后得到 `pub-<hash>.r2.dev`。测试方便，但限速，不用于正式读者。
    - **Custom Domains**：绑定一个 DNS zone 在同一个 Cloudflare 账号下的域名。正式读者用这个，能用上 Cloudflare 的缓存和安全设置，第 6 节的响应头规则也只在这里生效。

    两种方式下，公开 bucket 都只按精确 key 返回对象，不能列目录。
2. **建 R2 API token**（R2 → Manage API tokens），权限 **Object Read & Write**，只授予这一个 bucket。记下 Access Key ID、Secret Access Key 和 S3 endpoint `https://<account_id>.r2.cloudflarestorage.com`（结尾不带 `/<bucket>`），由用户自己存进 `$HOME/home_secret.toml`。agent 不读这个文件。
3. **填 `mise.toml` 的 `[env]` 配置区**（变量的含义见 [01-pipeline.md](01-pipeline.md) 第 8 节）。非敏感值直接写；三个凭证用 home-secret-toml CLI 读，把 `PLACEHOLDER` 换成该凭证在 `home_secret.toml` 里的 key path：

    ```toml
    ULBLOG_R2_BUCKET_NAME = "ubdemo-seed-bucket"
    ULBLOG_R2_DOMAIN_NAME = "ubdemo-blogs.example.com"   # r2.dev 主机名或自定义域名
    ULBLOG_R2_PREFIX_NAME = "ubdemo-prefix/blogs"
    ULBLOG_R2_ACCESS_KEY = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"
    ULBLOG_R2_SECRET_KEY = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"
    ULBLOG_R2_ENDPOINT = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"
    ```

    读不到的凭证会变成空字符串，mise 照常加载，本地任务照常能跑，只有碰 R2 的命令报 "config not set" 并退出。遇到这个，让用户自己把 `PLACEHOLDER` 换成自己的 key path，不要替他填，**永远不要打印凭证的值**。
4. **源仓库保持 private**，理由见 [00-design.md](00-design.md) 第 8 节。

配置好之后，先跑一次 `mise run ulblog-build-real-run` 和 `mise run ulblog-deploy`（dry-run）确认能连上 bucket，再由用户跑 real-run。R2 报错时 CLI 会打印一段 JSON，带上最常见配置错误的提示（bucket 不存在多半是 endpoint 写错了账号或多带了路径；拒绝访问多半是 token 和 endpoint 不属于同一个账号，或没给这个 bucket 读写权限）。

---

## 2. prefix 既是 key 前缀也是 URL 路径

`ULBLOG_R2_PREFIX_NAME` 同时用于 bucket key 和公开链接：对象在 `<prefix>/<blog_id>/` 下，链接是 `https://<domain>/<prefix>/<blog_id>/index.html`。选一个愿意出现在读者链接里的 prefix。让 bucket 前缀和公开路径不同（例如 bucket 前缀 `public-blogs/`、公开路径 `/blogs/`）需要 Cloudflare Transform Rule 加一个单独的 URL 前缀配置，本项目不支持（[00-design.md](00-design.md) 第 4 节）。

之后改域名或 prefix，工具管的链接都能自动更新：README 里除了生成的 `## 文章目录` 和本地链接行，不存任何公开链接，重跑一次 `mise run ulblog-build-real-run` 两者都会刷新，再部署。旧配置下的构建不能部署，构建清单会拦下（[01-pipeline.md](01-pipeline.md) 第 6 节）。

但要知道两个后果：

- **改 prefix 等于换掉所有 URL。** 读者手里的旧链接要靠旧对象继续留在 bucket 里才能打开，所以换 prefix 之后不要急着清理旧 prefix 下的对象（`delete-orphans` 只看当前 prefix，本来也不会碰旧的）。
- **作者在正文里手写的跨篇链接不会被改写。** 它们是正文的一部分，构建原样保留，prefix 或域名一变就全部指向旧地址。这也是不建议手写跨篇链接的又一个理由（[00-design.md](00-design.md) 第 9 节）。

---

## 3. 上传怎么比对

`publish`（`mise run ulblog-deploy[-real-run]`）用 boto3 的 `put_object` 对 R2 的 S3 端点上传，不用 `aws s3 sync`：

- **只列一次远端。** 先用一次 ListObjectsV2（分页由 boto3 处理，每页 1000 个）拿到 prefix 下全部 key 和 ETag。
- **比对在主线程做。** 拿构建清单里每个文件的 MD5（构建时就算好了，不再读本地文件）和远端 ETag 比较，只有新增或变了的才上传。`aws s3 sync` 比的是大小和时间，而每次构建都重写 `index.html`，它会每次全量上传。
- **上传并发。** 变了的文件交给线程池并发上传，默认 16 个线程，CLI 用 `--workers` 调。
- **ETag 就是 MD5。** `put_object` 永远是单段上传，所以 ETag 等于正文的 MD5。超过 5 MB 的文件拒绝上传，因为分段上传会破坏这个比较（[05-assets.md](05-assets.md) 第 3 节）。
- **正文校验。** 发送 `Content-MD5`，传输中损坏的正文会被 R2 拒收。`Content-Type` 按显式的扩展名映射设置，`index.md` 是 `text/markdown; charset=utf-8`。
- **只上传白名单里的文件。** `<blog_id>/<file>` 形式、扩展名在白名单里的文件，以及名叫 `index.md` 的文件。`.DS_Store` 之类的杂文件到不了 bucket。
- **两个例外按精确路径放行。** 共享的 `_vendor/mermaid@<版本号>/mermaid.min.js` 上传时带 `Cache-Control: public, max-age=31536000, immutable`，只有至少一页有 mermaid 图时它才存在；私人搜索页 `<slug>/index.html` 只在配置了 slug 时存在。

**输出分两段，形状故意不同：**

1. **进度**：每上传完一个文件打一行 `⬆️ [i/n] <URL>`，按完成顺序，所以顺序不固定。
2. **汇总**：一条 `=` 分隔线下，按 `blogs/` 的目录顺序，每个源 README 一块（`<源路径>  →  <blog_id>/`），列出它新建或更新的每个文件，附本地绝对路径（📄）和公开 URL（🌐），大多数终端里都能直接点开；然后是 vendor 文件和搜索页。没变的文件只计数，不逐个列出。最后一行是 `🎉 done: 🟢 create=…, 🟡 update=…, 🔵 skip=… (unchanged)`。

dry-run 打印同样的汇总，动词换成 would。部署从不删除任何东西。

---

## 4. 清理孤儿

`delete-orphans`（`mise run ulblog-delete-orphans[-real-run]`）对比本地 `tmp/build/blogs/` 和 bucket prefix，列出远端有、本地最新构建里没有的对象，real-run 时按每批 1000 个删除。什么时候会有孤儿、标准顺序是什么，见 [01-pipeline.md](01-pipeline.md) 第 5 节；它在什么情况下拒绝执行，见同一份第 6 节。

操作上要注意的：

- **dry-run 报告逐条看。** 每条孤儿打印成完整 URL。确认每一条确实是要删的（删掉的博文目录、被替换的旧图片、改成 draft 的博文、旧搜索页），再把 real-run 命令交给用户。
- **`_vendor/` 下的对象永远不算孤儿。** 升级 mermaid 后旧版本留在 bucket 里，手里还有旧页面的读者不受影响。
- **删除不可撤销。** 删掉的博文，持有链接的每个读者都打不开了，它的 `blog_id` 也永不给别的博文用。
- 被拒绝时按报错提示做（多半是先跑 `mise run ulblog-build-real-run`；孤儿还在非草稿 README 里的，要么那篇本不该删，要么给它加 `draft: true` 再构建），不要绕过。

---

## 5. 私人搜索页（可选）

为什么允许它、它只索引什么、风险在哪，见 [00-design.md](00-design.md) 第 8 节。

### 启用

1. 生成 slug：`.venv/bin/ulblog new-search-slug`。最好由用户自己在终端跑，slug 就不会出现在对话记录里；agent 跑了的话，结果只交给用户，不要写进任何文件。
2. 由用户写进 `mise.local.toml`（git-ignored），**不要**写进 `mise.toml`：

    ```toml
    [env]
    ULBLOG_SEARCH_SLUG = "<20 位 slug>"
    ULBLOG_GITHUB_REPO_URL = "https://github.com/<owner>/<repo>"  # 可选，路径列链到 GitHub 源文件
    ```

3. `mise run ulblog-build-real-run`，再由用户部署（`mise run ulblog-deploy-real-run`，或者 `mise run ulblog-all-real-run`）。真上传的最后一行打印搜索页的完整地址 `🔎 search page: https://<domain>/<prefix>/<slug>/index.html`，收藏它即可。日志和 JSON 的其他地方、所有 dry-run 都把 slug 显示成 `<search-page>`。本地预览：`tmp/build/blogs/<slug>/index.html`。构建的 JSON 里 `search_entries` 是搜索页收录的页面数。

### 用法

按 `/` 跳到搜索框；下拉框列前 8 条，↑↓ 选择，回车打开（Cmd/Ctrl+回车新标签页打开）；下方表格边输边搜，四列依次是源文件路径（设了 `ULBLOG_GITHUB_REPO_URL` 时链到 GitHub）、类型（系列或博文）、标题（链到页面，下面附简介）和 `blog_id`，路径、标题和 ID 都有复制按钮。

搜索框下面有两个类型筛选按钮：系列、博文，默认都打开，点一下关掉或打开，表格和下拉框都只列打开的类型。分组不构建页面，不在搜索页里。

### 搜索规则

- 收录每一个会发布的页面：subgroup 和非草稿博文，`blog_id` 和 H1 都 VALID 的。
- 只搜 `blog_id`、标题、简介和目录名，**不搜正文**（理由和实测数字见 [00-design.md](00-design.md) 第 8 节）。要搜正文，用本地的 `/ulblog-search` skill。
- 不区分大小写的**子串匹配**。空格分隔多个词表示「都要包含」。
- **中文不分词**，直接按子串匹配。一个中文词没有精确命中时，退一步看「它的每一对相邻字是否都出现」，命中的结果排在精确命中之后。
- 匹配权重从高到低依次是 ID、标题、简介、目录名。

### 换 slug（怀疑地址泄露时）

1. 用户自己跑 `.venv/bin/ulblog new-search-slug` 生成新 slug，换进 `mise.local.toml`。
2. `mise run ulblog-build-real-run`。
3. 用户跑 `mise run ulblog-deploy-real-run`，新地址出现在最后一行。
4. `mise run ulblog-delete-orphans`（dry-run），旧搜索页 `<旧 slug>/index.html` 作为孤儿出现在列表里（它已经作废，所以这里显示完整地址没关系）；确认后用户跑 `mise run ulblog-delete-orphans-real-run`。

只改配置不重新构建，部署和清理孤儿都会拒绝执行，所以不会出现线上仍是旧页面而你以为已经换了的情况。

---

## 6. 可选加固：给所有对象加 `X-Robots-Tag`

HTML 页已经带 `noindex,nofollow` meta，但 `index.md` 和图片带不了 meta。要覆盖它们，在 Cloudflare 自定义域名的 zone 上加一条 **Response Header Transform Rule**：匹配 `<domain>/<prefix>/*` 的请求，设置响应头 `X-Robots-Tag: noindex, nofollow`。这条规则对 `r2.dev` 域名无效，只能用在自定义域名上。它是可选的，和 noindex 一样只保护可发现性，不改变 URL 不可枚举这个核心保证（[00-design.md](00-design.md) 第 5 节）。

---

## 7. 给脚本和 agent 的输出

每个批量命令有两个互相独立的开关：`--verbose` 把进度打到 stderr，`--print-json`（默认开）把结果 JSON 打到 stdout。mise 任务用 `--verbose=True --print-json=False` 给人看；脚本用 `--print-json` 解析 stdout。每个命令输出的 JSON 字段见本 skill 编号 14 的 reference。

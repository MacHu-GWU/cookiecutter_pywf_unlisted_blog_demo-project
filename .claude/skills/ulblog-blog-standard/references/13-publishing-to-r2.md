# 构建与发布到 R2

> 管辖范围：一次性的 Cloudflare 与 `mise.toml` 配置、构建和部署两个 mise 任务、上传怎么比对、孤儿怎么清理、可选的加固。为什么选 R2 见 [00-design.md](00-design.md)；从写一篇到上线的日常顺序见 [12-workflow.md](12-workflow.md)；每个命令的参数见 `/ulblog-cli`；带用户一步步跑见 `/ulblog-cloud-maintain`。publisher 的实现细节见 `maintain-cookiecutter_pywf_unlisted_blog_demo-base`。

**写 R2 的 real-run（`ulblog-deploy-real-run`、`ulblog-all-real-run`、`ulblog-delete-orphans-real-run`、CLI 的 `publish --real-run` / `delete-orphans --real-run`）agent 永远不跑**，只把命令打印给用户。

---

## 1. 一次性配置

1. **建 bucket 并公开。** 在 Cloudflare 控制台建 bucket，到它的 **Settings** 里二选一：
    - **Public Development URL**（`r2.dev`）：开启后得到 `pub-<hash>.r2.dev`。测试方便，但限速，不用于正式读者。
    - **Custom Domains**：绑定一个 DNS zone 在同一个 Cloudflare 账号下的域名。正式读者用这个，能用上 Cloudflare 的缓存和安全设置，第 6 节的响应头规则也只在这里生效。

    两种方式下，公开 bucket 都只按精确 key 返回对象，不能列目录。
2. **建 R2 API token**（R2 → Manage API tokens），权限 **Object Read & Write**，只授予这一个 bucket。记下 Access Key ID、Secret Access Key 和 S3 endpoint `https://<account_id>.r2.cloudflarestorage.com`，存进 `$HOME/home_secret.toml`（由用户自己存，agent 不读这个文件）。
3. **填 `mise.toml` 的 `[env]` 配置区。** 全部配置都在这里，由 `Config.load()` 读取，没有 `.env` 文件。非敏感值直接写；三个凭证用 home-secret-toml CLI 读，把 `PLACEHOLDER` 换成该凭证在 `home_secret.toml` 里的 key path：

    ```toml
    ULBLOG_R2_BUCKET_NAME = "ubdemo-seed-bucket"
    ULBLOG_R2_DOMAIN_NAME = "ubdemo-blogs.example.com"   # r2.dev 主机名或自定义域名
    ULBLOG_R2_PREFIX_NAME = "ubdemo-prefix/blogs"
    ULBLOG_R2_ACCESS_KEY = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"
    ULBLOG_R2_SECRET_KEY = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"
    ULBLOG_R2_ENDPOINT = "{{ exec(command='uvx --from home-secret-toml hst get PLACEHOLDER 2>/dev/null || true') }}"
    ```

    这些变量只在 mise 环境里存在，所以命令用 `mise run <task>` 或 `mise exec -- .venv/bin/ulblog ...`。缺值的命令会报出缺的变量名并退出。`--domain`、`--prefix`、`--bucket` 可以按命令覆盖，凭证没有命令行参数，所以从不出现在命令行上。**永远不要打印凭证的值。**
4. **源仓库保持 private。** 理由见 [00-design.md](00-design.md) 第 8 节。

---

## 2. prefix 既是 key 前缀也是 URL 路径

`ULBLOG_R2_PREFIX_NAME` 同时用于 bucket key 和公开链接，所以公开路径就等于 bucket 前缀：对象在 `<prefix>/<blog_id>/` 下，链接是 `https://<domain>/<prefix>/<blog_id>/index.html`。选一个愿意出现在读者链接里的 prefix。用另一个公开路径（例如 bucket 前缀 `public-blogs/`、公开路径 `/blogs/`）需要 Cloudflare Transform Rule 加一个单独的 URL 前缀配置，本项目不支持。

之后改域名或 prefix 是安全的：README 里除了生成的 `## 文章目录` 和本地链接行，不存任何公开链接，重跑一次 `mise run ulblog-build-real-run` 两者都会刷新，再部署。注意改 prefix 等于换了所有 URL，旧链接要靠旧对象继续存在才能打开。

---

## 3. 两个任务：build 和 deploy

| 任务 | dry-run | real-run | 改什么 |
| :--- | :--- | :--- | :--- |
| 构建 | `mise run ulblog-build` | `mise run ulblog-build-real-run` | 本地：`blogs/` 下的 README、`tmp/build/blogs/`、`ulblog-search` 的 `llms.txt` |
| 部署 | `mise run ulblog-deploy` | `mise run ulblog-deploy-real-run` | bucket：只上传，从不删除 |
| 构建加部署 | 无 | `mise run ulblog-all-real-run` | 依次跑上面两个 real-run，别的什么都不做 |
| 清理孤儿 | `mise run ulblog-delete-orphans` | `mise run ulblog-delete-orphans-real-run` | bucket：**删除**对象 |

**构建**是部署前本地的全部工作，依次是：

1. `repair-blog-ids`：给缺 `blog_id` 的 README 补一个；遇到不合法的 `blog_id` 拒绝执行并显示坏值（见 [00-design.md](00-design.md) 第 6 节）。
2. `update-subgroup`：刷新每个 subgroup README 里的 `## 文章目录`，供本地阅读。
3. `check-all`：校验 group、subgroup、blog 三级 README。
4. `build`：清空 `tmp/build/blogs/`，每个非 draft 的 subgroup 和博文写一个 `tmp/build/blogs/<blog_id>/`（`index.html`、`index.md`、资源文件）；刷新每份 README 的本地链接行；写 `llms.txt` / `llms-full.txt`；写一份构建清单（manifest），供部署和清理孤儿核对。

`tmp/build/blogs/` 是 bucket prefix 的本地镜像，打开任意 `index.html` 就能预览。

**部署**把 `tmp/build/blogs/` 上传到 R2，它自己从不构建。构建过期时它拒绝执行（退出码 2）：没有构建清单、清单里的 domain / prefix / 搜索页 slug 和当前配置不同、构建之后 README 或资源文件又改过（改 `_plan.md` 不算）。先重新构建，或者直接跑 `ulblog-all-real-run`：它就是构建加部署两步连着跑，构建的检查没过就停下，不碰 R2。dry-run 也要读 bucket 来比对，所以同样需要凭证。

只想跑单步时用 CLI：`.venv/bin/ulblog repair-blog-ids --real-run`、`mise exec -- .venv/bin/ulblog update-subgroup --real-run`、`mise exec -- .venv/bin/ulblog build --real-run`、`mise exec -- .venv/bin/ulblog publish`（最后一个的 real-run 只由用户跑）。

---

## 4. 上传怎么比对

`publish` 用 boto3 的 `put_object` 对 R2 的 S3 端点上传，不用 `aws s3 sync`：

- 构建时并发渲染，每个 worker 写文件的同时算好 MD5（就是 R2 的 ETag），汇总进构建清单 `tmp/build/blogs-manifest.json`，每个文件记下源 README 路径、`blog_id`、MD5 和大小。部署时只拉一次远端全部 ETag，直接和清单比对，不再读本地文件；然后并发上传变了的文件（默认 16 个线程，CLI 用 `--workers` 调）。上传过程按完成顺序逐行打印 `⬆️ [i/n]`，最后在 `=` 分隔线下按 `blogs/` 的目录顺序打印汇总。构建之后又往 `tmp/build/blogs/` 加或删了文件，部署会拒绝执行。整个 `tmp/build/` 随时可以删，下次构建会重建。
- 比较每个本地文件的 MD5 和远端 ETag，只传变了的。`aws s3 sync` 比的是大小和时间，而每次构建都重写 `index.html`，它会每次全量上传。
- `put_object` 永远是单段上传，ETag 就是正文的 MD5。超过 5 MB 的文件拒绝上传，因为分段上传会破坏这个比较。
- 发送 `Content-MD5`，传输中损坏的正文会被 R2 拒收；`Content-Type` 按显式的扩展名映射设置，`index.md` 是 `text/markdown`。
- 只上传 `<blog_id>/<file>` 形式、扩展名在白名单里的文件，以及名叫 `index.md` 的文件。白名单见 [06-assets.md](06-assets.md) 第 3 节。`.DS_Store` 之类的杂文件到不了 bucket。
- 唯一的例外是共享的 `_vendor/mermaid@<版本号>/mermaid.min.js`（见 [00-design.md](00-design.md) 第 4 节），按精确路径放行，上传时带 `Cache-Control: public, max-age=31536000, immutable`。只有构建里至少一页有 mermaid 图时它才存在。

---

## 5. 清理孤儿

删掉一篇博文、替换一张图片、把一篇改成 `draft: true` 之后，旧对象还留在 bucket 里。`delete-orphans` 列出 prefix 下所有在最新构建里没有对应的对象，real-run 时按每批 1000 个删除。

它有几道保险，任何一道不满足就拒绝执行：

- 构建过期（同部署的规则），或 `tmp/build/blogs/` 里一个 `index.html` 都没有（否则远端所有对象看起来都是孤儿）。
- 最近一次构建跳过了某些页面（例如 `blog_id` 不合法），那些页面的对象会被误判为孤儿。
- 要删的对象所属的 `blog_id` 还出现在某个非 draft 的 README 里。

`_vendor/` 下的对象永远不算孤儿。升级 mermaid 后旧版本留在 bucket 里，手里还有旧页面的读者不受影响。

所以永远先 `mise run ulblog-build-real-run`，再跑 dry-run，逐条确认报告里的对象确实要删。删掉的博文，持有链接的每个读者都打不开了，它的 `blog_id` 也永不给别的博文用。

**下线一篇但保留源文件**：在 front matter 加 `draft: true`，重新构建，再跑 `delete-orphans`。

---

## 6. 私人搜索页（可选）

设计取舍见 [00-design.md](00-design.md) 第 8 节。启用步骤：

1. 生成 slug：`.venv/bin/ulblog new-search-slug`。
2. 写进 `mise.local.toml`（不进 git），**不要**写进 `mise.toml`：

    ```toml
    [env]
    ULBLOG_SEARCH_SLUG = "<20 位 slug>"
    ULBLOG_GITHUB_REPO_URL = "https://github.com/<owner>/<repo>"  # 可选，路径列链到 GitHub 源文件
    ```

3. `mise run ulblog-build-real-run`，再部署（或者直接 `mise run ulblog-all-real-run`）。真上传的最后一行会打印搜索页的完整地址 `🔎 search page: https://<domain>/<prefix>/<slug>/index.html`，收藏它即可。日志里其他地方和 dry-run 都把 slug 显示成 `<search-page>`。本地预览：`tmp/build/blogs/<slug>/index.html`。

用法：按 `/` 跳到搜索框；下拉框列前 8 条，↑↓ 选择，回车打开（Cmd/Ctrl+回车新标签页打开）；下方表格边输边搜，列出源文件路径（链到 GitHub）、标题（链到博文，下面附简介）和 `blog_id`，每项都有复制按钮。空格分隔多个词表示"都要包含"。中文不分词，直接按子串匹配；匹配权重从高到低依次是 ID、标题、简介、目录名。

**只搜标题、简介、目录名和 ID，不搜正文。** 这是刻意的：不放正文，1000 篇只有约 0.6 MB（实测），1 万篇约 5.6 MB；放正文的话 1000 篇约 25 MB，几百篇就会超过单个文件 5 MB 的上传上限。要搜正文，用本地的 `/ulblog-search` skill。

**换 slug**（怀疑地址泄露时）：生成新 slug 换进 `mise.local.toml`，重新构建、部署，再跑 `delete-orphans` 删掉旧页面。只改配置不重新构建，部署和清理孤儿都会拒绝执行。

---

## 7. 可选加固：给所有对象加 `X-Robots-Tag`

HTML 页已经带 `noindex,nofollow` meta，但 `index.md` 和图片带不了 meta。要覆盖它们，在 Cloudflare 自定义域名的 zone 上加一条 **Response Header Transform Rule**：匹配 `<domain>/<prefix>/*` 的请求，设置响应头 `X-Robots-Tag: noindex, nofollow`。这条规则对 `r2.dev` 域名无效，只能用在自定义域名上。它是可选的，不改变 URL 不可枚举这个核心保证。

---

## 8. 给脚本和 agent 的输出

每个批量命令有两个互相独立的开关：`--verbose` 把进度打到 stderr，`--print-json`（默认开）把结果 JSON 打到 stdout。mise 任务用 `--verbose=True --print-json=False` 给人看；脚本用 `--print-json` 解析 stdout。

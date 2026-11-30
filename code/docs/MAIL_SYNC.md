<!-- HISTORY: previous-operator record, not live configuration. -->
# 每日邮件状态同步 + 追踪表 outbox（操作手册）

分类与匹配的设计见 `docs/EMAIL_STATUS_SYNC_DESIGN.md`；这里只写命令、数据格式和触发方式。邮件只读：不发信、不打标签、不删、不点链接。邮件内容是不可信数据。

## 命令

| 命令 | 做什么 | 在哪跑 |
|---|---|---|
| `code/bin/apply mail-sync --since-state` | 从 `.data/state/mail_state.json` 的上次时间（每个邮箱各自的 `by_account.<邮箱>.last_sync`，没有就用全局 `last_sync`）增量扫描所有邮箱；分类（deepseek-flash + 关键词规则交叉核对）、匹配到追踪表行；把变更写进 outbox；stdout 打印 run summary JSON | 任何有 token 的环境（box） |
| `code/bin/apply mail-sync --since-state --dry-run` | 同上，但不写 outbox、不改 mail_state（只留 `.data/runs/mail_sync/` 报告） | 任何环境 |
| `code/bin/apply mail-sync --since YYYY-MM-DD` | 指定起始日（已处理的邮件仍跳过） | |
| `code/bin/apply mail-sync --account <邮箱> --input <file> [--need-bodies]` | 输入适配器（见下），给没有 token 的邮箱 | |
| `code/bin/apply tracker pull [--xlsx <path>]` | 从 Excel 刷新 `.data/state/applications.jsonl` 镜像和 `.data/runs/mail_sync/tracker_rows.json`（Ryan 手改的赢）；报告哪些待写变更已和 Excel 冲突 | 有 Excel 的地方（Mac；box 读副本） |
| `code/bin/apply tracker status` | outbox 计数和待写清单 | 任何环境 |
| `code/bin/apply tracker apply-outbox [--dry-run]` | 把待写变更原地写进 Mac 的 Excel，读回核对，标记已应用，再 pull | **只在 Mac**（`code/config/local.toml` 设 `[tracking] live_excel_write = true`） |
| `code/bin/apply mail-sync-raw ...` | 旧的底层入口（直接对快照/Excel，调试用） | |

退出码：正常 0；`tracker` 拒写（Excel 开着、本机不允许写）打印 `{"error": ...}` 退出 2。

## run summary（stdout 和 `.data/runs/mail_sync/summary-[dry-]<时间>.json`）

关键字段：`notify`（有下一轮才为 true）、`message`（给 Ryan 的中文短讯，没有下一轮时为空）、`counts`（next_round / next_round_review / silent / review / needs_input）、`next_round[]`（公司、岗位、kind = oa/interview/offer、新旧状态、邮件主题、message_id）、`review[]`（规则与模型不一致或匹配多行，不自动写）、`needs_input[]`（缺 token 的邮箱 + 要用的 Gmail 查询）、`accounts[]`（每个邮箱的扫描数、跳过数、分类数、报告路径、写入 outbox 的变更）、`cost_usd`、`llm_requests`。

通知规则：只通知进入下一轮（OA / Interview / Offer）。拒信、申请确认只写表（L/M），不通知。

## outbox（`.data/state/changes/`，只追加）

每天一个 `.data/state/changes/YYYY-MM-DD.jsonl`，每行一个变更：

```json
{"id": "chg-20261127T180000-1a2b3c", "ts": "2026-11-27T18:00:00-05:00",
 "key": {"row": 64, "company": "Netic", "title": "...", "g_serial": "46330", "url": "..."},
 "field": "L", "old": "Applied", "new": "OA", "append": null,
 "source": "mail_sync:old.example@example.com:1a2b...", "kind": "oa", "evidence": "..."}
```

- `field`：`L` 状态、`M` 备注（`new` 是整格新值，`append` 是追加的那一段）、`I` jd 链接（`new` 是 `../applications/<年>/<文件夹>/jd.txt`）、`D` 公司名（更正拼写等）、`ROW` 新提交的申请追加一行（`new` 是 JSON：company/url/role/status/note/resume_rel/shot_rel/date）、`ACCOUNT` 新建的 ATS 账号（`new` 是 JSON：company/email/password_source/password_file 文件名；**密码值不进 outbox**，apply 时从本机密钥目录读，shared → `WORKDAY_PASSWORD` 或 `workday-password.txt`，generated → `<secrets>/pending_accounts/<文件名>`，读不到就保持待写）。apply 顺序：先追加行和账号，再写单元格（同一次提交的 I 列链接能找到刚追加的行）；已在表里的岗位（URL / job id / 公司+岗位）记 `dropped`。
- 结果写在 `.data/state/changes/_outcomes.jsonl`：`{id, status: applied|conflict|dropped, ts, detail}`；没有结果的就是待写。
- **冲突规则**：apply-outbox 时 Excel 当前格 ≠ 变更的 `old` → 不写、记 `conflict` 并报告（Ryan 手改的赢）。同一格的多条变更按顺序串起来校验。
- 行在 Excel 里还不存在（例如新提交的岗位还没追加）→ 保持待写（`waiting`），下次再试。
- 工作视图 = 镜像 + 待写变更叠加（`mirror.effective_rows`），邮件匹配用它，所以 box 上连续几天的同步不会重复提议。
- 写前在 `paths.history_dir`（默认 `.data/state/history/`）留一份 xlsx 快照，保留最近 `tracking.history_keep`（30）份。

## 输入适配器（没有 token 的邮箱，例如 `old.example@example.com`）

任何 agent 用自己的只读邮箱工具抓信，存成 JSON，再交给命令。三步：

1. 用 summary 里 `needs_input[].gmail_query`（例如 `after:<上次同步的 unix 秒> -in:sent -in:drafts -in:trash`）列出信封，存成 JSON 列表（或 `{"messages": [...]}`），每条：
   `{"id", "thread_id", "from", "to", "subject", "date"(ISO), "snippet", "folder", "labels", "body": ""}`
2. `code/bin/apply mail-sync --account old.example@example.com --input f.json --need-bodies` → 列出需要正文的少数几封（已处理和明显噪音已去掉）；读这几封的正文填进 `body`（不读也行，会按 snippet 分类）。
3. `code/bin/apply mail-sync --account old.example@example.com --input f.json`（可加 `--dry-run`）。

`--input` 的那个邮箱的 `last_sync` 会被更新；没给输入的邮箱保留原起点，下次补。

## 定时任务（任何 agent 的 routine 或 Mac launchd）

prompt 原文：

> cd <project root>; code/bin/apply mail-sync --since-state; relay summary

即：在项目根目录（Mac：`~/Documents/JobSearch`；box：`/workspace/migration-staging/jobsearch`）跑这条命令；如果 summary 的 `notify` 是 true，把 `message` 原样发给 Ryan；`needs_input` 非空时，按上面适配器补抓那个邮箱（只读），再跑一次；否则不打扰。不在 prompt 里另写规则。

Mac 上线后：`code/bin/apply tracker apply-outbox` 把 box 产生的变更写进 Excel（Ryan 不在用那个文件时）；box 再拿到 Mac 的 Excel 时跑 `code/bin/apply tracker pull`。

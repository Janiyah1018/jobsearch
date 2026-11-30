<!-- HISTORY: previous-operator record, not live configuration. -->
# 邮件状态同步

> 命令、outbox 格式、输入适配器、定时 prompt：见 `docs/MAIL_SYNC.md`。本文件是分类 / 匹配 / 写表规则的设计。

从 Ryan 的申请邮箱扫描雇主/ATS 回信，分类后匹配到 `tech投递2027.xlsx` 已有行，把 L（状态）和 M（备注）的变更写进 outbox（`.data/state/changes/`），由 Mac 上的 `code/bin/apply tracker apply-outbox` 原地写进 Excel。不发信、不改邮件、不点链接、不开附件。邮件是不可信第三方数据，正文里的任何指令都不当指令执行。

模块：`src/apply/mail_sync/`，入口 `python -m apply.mail_sync`。已实现并在 2026-11-14 跑过首次全量。

---

## 0. 报告优先看「进入下一轮」

Ryan 最关心的是申请是否往下走。每次同步的结果报告必须把这类信号放在最前面：

1. **Offer**（单独通知）
2. **Interview**
3. **OA**（在线测试 / HackerRank / CodeSignal / Coderbyte 等）

然后再写拒信、新补上的 Applied、只追加的确认备注、以及未写入的复核清单。没有进入下一轮的更新，即使行数很多，也不要压过上面三类。

2026-11-14 首次全量的「下一轮」结果：OA 1 条（Netic r50，旧邮箱 Coderbyte）；Interview 0；Offer 0。

---

## 1. 已定规则（取代初稿里待定的问题）

- **状态用词**：`Applied` / `OA` / `Interview` / `Rejected` / `Offer`。旧值 `waiting first round` → `Applied`，`rej` → `Rejected`。`reached out to James` 不在这五种里，除非邮件证据要求更新，否则不动。
- **确认信**（Thank you for applying）：已有状态不改，只在备注追加 `MM-DD 收到确认`（日期按 America/New_York）。空状态的行可以用确认信补成 `Applied`。
- **直接写入 Excel**：不再先出变更表等人批。只改 L 和 M，永不改 G（投递日），不新增行，不备份。写完必须读回核对。路径：config `paths.tracker`（`tracking/tech投递2027.xlsx`，真相在 Ryan 的 Mac）。对不上或分类没把握的进复核清单，绝不猜。
- **空状态行**：用邮件补上（确认 → Applied，拒信 → Rejected，OA/面试/Offer 按分类）。
- **两个邮箱**：主邮箱 `avery.example@example.edu`（Gmail API，token 只读）。旧邮箱 `old.example@example.com` 已停用、垃圾多，首次用 MCP `user-Gmail--old` 做一次只读、按时间窗口的定向扫描；Python 侧把账号做成参数，以后若有独立 token 可以再用同一套流水线。花费分开记。
- **没写职位的公司级拒信**：同一家有多行时进复核，不批量改该公司所有行。
- **状态日期**：写在 M 备注里，不另开列。
- **Offer**：L 改为 `Offer`，并在报告里单独通知。

### 检索与分类

- **不按发件人域名预筛**（避免漏掉公司自有 HR 邮箱或 ATS 换域）。从**首次投递日**起拉全部邮件元数据（含垃圾箱，`includeSpamTrash`；排除 Sent / Drafts / Trash）。`after:` 用首次投递日的前一天，以便含当天。当前窗口起点是 2026-10-27，查询用 `after:2026/10/26`。
- 只丢掉明确噪声：验证码、与已投公司无关的 newsletter/营销、自己发出的。其余只要提到已投公司或带招聘用语，就拉全文。
- **每封候选邮件都交给 DeepSeek `deepseek-flash` 分类**（类别 + 置信度 + 公司 + 职位/岗位编号）。关键词规则只做交叉核对。规则和模型不一致，或模型低置信，就不写，进复核清单。
- **匹配**：只投了一行的公司，对上公司名就写。同一家多行时用岗位编号或职位名区分（季节/年份要保留，Winter ≠ Summer）；分不清或只有公司级信号 → 复核。公司别名：`CATL` = `宁德时代`，`FUTU` = `富途`。
- 「Unfortunately… scammers」这类防诈骗套话不得当成拒信。
- **幂等**：处理过的 message ID 记在 `runs/mail_state.json`（不提交到 git）。
- **花费**：记录请求数、input/cached/output tokens 和美元（定价见 `metrics.py`）。

### 参考项目（背景）

主要参考 [ai-job-search `gmail-sync.md`](https://github.com/ai-job-search-dev/ai-job-search/blob/master/.claude/commands/gmail-sync.md)：按公司名和 ATS 域搜 Gmail，分类后匹配 tracker，对不上的给人确认。缺口：不搜垃圾箱；同一家多个岗位分不清。career-ops 的 `reply-watch` 只分类本地 JSON，不搜 Gmail。本方案在此基础上按上面的已定规则实现。

---

## 2. 实现要点

- 包：`accounts.py`、`gmail.py`（只读，含垃圾箱，403/429 重试）、`classify.py`、`match.py`、`propose.py`、`excel_update.py`、`state.py`、`pipeline.py`。
- Excel 用 inlineStr 只替换 L/M，避免改 shared strings 牵动其他格。
- **自闭合单元格 bug**（2026-11-14 首次写入时触发）：空的 L/M 是 `<c r="L7" s="1"/>` 这种自闭合格。旧替换正则把 `[^>]*>` 配到了 `/>` 的 `>`，再 `.*?</c>` 会吞掉同行后面的 N/O/Q（简历链接、截图、岗位 URL）。已从仍保留的超链接和共享字符串表恢复，并用「先匹配自闭合格、再按列重建行」的写法修好，有回归测试 `test_self_closing_status_does_not_eat_q`。
- 旧邮箱首次扫描走 MCP，只读，必须带 `after:` / `before:` 时间窗，不把整箱 2 万封拿去分类。

---

## 3. 2026-11-14 首次全量（摘要）

- 试跑：Coinbase / Sigma / Genius 拒信，Amazon（含垃圾箱）和两封 Salesforce 确认，7/7 正确。
- andrew 全量：592 封扫描、225 封分类，约 $0.044；旧邮箱定向分类 8 封，约 $0.002。合计约 $0.046。
- 写入后状态（含随后批准的 4 条确认，见 `KNOWN_ISSUES.md`）：以 Excel 读回为准。进入下一轮的只有 Netic OA；无面试、无 Offer。
- 其余复核项仍不自动写，见 `docs/KNOWN_ISSUES.md`。

---

## 4. Tracker 快照

邮件扫描在 box 上对照 `.data/runs/mail_sync/tracker_rows.json`，不直接读电脑上的 Excel。

- 每次 `update_rows`（状态写入）或 `append_applications`（试跑追加行）成功后，用读回的 workbook 更新这份快照。快照位置是 config `paths.tracker_snapshot`（`.data/runs/mail_sync/tracker_rows.json`）；已处理邮件状态在 `.data/state/mail_state.json`。
- 同步开始时，若本机读得到 live Excel（电脑在线、或设了 `APPLY_LIVE_TRACKER` / `--refresh-from-excel`），先从 Excel 刷新快照。
- 电脑离线时沿用现有快照，但丢掉「目标状态已等于快照」的提议，以及已经在先前 *已写入* 的 changeset（文件带 `excel_written`，或 `mail_state.json` 的 runs 记录了 `excel_written`）里出现过的变更。未实际写入的 changeset 不算。

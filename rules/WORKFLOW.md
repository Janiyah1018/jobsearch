# 流程规则（WORKFLOW）

流水线怎么跑、什么时候算成功、东西存哪、怎么写表。填表的具体答案只看 `rules/FORM_ANSWERS.md`，简历只看 `rules/RESUME.md`，cover letter / cold email 只看 `rules/WRITING.md`。本文件与它们不重复；冲突时：填表答案以 FORM_ANSWERS 为准，个人事实以 `profile/all_info.txt` 为准，Ryan 的最新口头决定优先并回写到对应文件。

整理自 2026-11-01 至 11-27 Ryan 的确认（原 `WORKFLOW_PREFERENCES.md`、旧 `AGENTS.md` 站立规则、`SYNC_README`）。时间一律 America/New_York。

## 1. 流程

抓取 → P2 选岗与选简历 → P1 填表 → 核对 → 提交一次 → 确认 → 归档 → 写追踪表 → mail_sync 回写后续状态。P4（`python -m apply.orchestrate`）串成一条命令。P3（按 JD 定制简历）未建。

- 岗位来自第三方持续维护的聚合源（`code/scraper/config/sources.json`），Ryan 不维护公司列表。以雇主官网 JD 和申请页为准；同一岗位按雇主 + requisition ID / 规范 URL 去重。
- 方向：SWE、AI / Applied AI / ML、DS、DA、DE、FDE 实习。
- 资格判断只按 `FORM_ANSWERS.md`「资格判断」。不因地点、Junior / Senior 字样跳过。
- agent 自己逐个处理：符合就投，不投或本轮无法继续就移出清单并在后台记原因与去重记录。没有面向 Ryan 的待审核队列；真卡住的进「待决定」，写清卡点和需要 Ryan 做什么（排查见 `code/docs/RUNBOOK_STUCK_JOB.md`）。
- 批次上限按实际 Submit 次数计；跳过、没填到提交、历史重试不占名额。

## 2. 简历选择

- 母版：AI、SWE（2028 / 2029 两版）、Data Engineer、General Data，定义只在 `code/config/templates.json`，文件在 `resumes/templates/<key>/`。
- 默认用最贴合的母版小幅 pivot；JD 明确需要时才做定制版（规则见 `RESUME.md`）。表单里的毕业时间 / 年级跟当次上传的简历走（见 FORM_ANSWERS）。

## 3. 填表与提交

- 每次点击或输入后读回页面实际保留的值：下拉选中项、复选框、附件。可滚动下拉先展开看真实选项，按含义匹配（United States / USA / US），再核对选中值。
- 多页表单每页核对必填项，点 Next 后确认真的进了下一页；原地不动就看页内校验提示，不盲点。新表单以当时页面为准。
- **禁止重复提交**：同一岗位最多点一次 Submit。点过但没看到确认页，记「未提交」，`resubmit_safe=false`，先核验页面 / 邮件，不自动重试。
- 验证码 / 反爬（CAPTCHA、DataDome、Cloudflare、Lever bot check）：记未提交并写原因；需要时 Ryan 在运行环境里手动过，不自动重试 Submit。
- 还有待决定项、或自动提交未获 Ryan 开启时，不提交。
- 申请须知 / 隐私声明可由 agent 阅读并确认（Ryan 2026-11-03）。

## 4. 状态

- **已提交**（追踪表写 `Applied`）：雇主页面明确显示提交成功（通常还有确认邮件）。只有这种才写追踪表。
- **待决定**：表已填好，但需要 Ryan 决定（AI 题、答不了的必填、成绩单、要不要提交）。
- **未提交**：失败、被拦、决定不投。
- 跳过 / 草稿 / 失败 / 待确认不写追踪表，但写 `.data/state/attempts.jsonl` 供去重和恢复。

## 5. 每份申请的归档

提交成功后建 `applications/<年>/<YYYY-MM-DD>_<公司>_<job id>/`，放：

- 实际上传的简历 PDF（原样，文件名 `Ryan Zhou Resume.pdf`）和对应 Word；
- 确认页截图（只在提交成功后截，不做提交前截图）或确认邮件；
- **`jd.txt`**：雇主 JD 全文，开头写岗位 URL 和抓取日期（Ryan 2026-11-27 改：JD 逐岗保存，取代旧的「JD 不逐岗保存」）；
- `meta.json`：岗位、平台、提交时间（ET）、各文件相对路径和 SHA-256、`jd_saved`。

定制简历另存一份在 `resumes/tailored/<方向>/<公司>/`，Word 命名「方向 - 公司 - 具体岗位.docx」。历史申请没有截图 / JD 的保持空缺，不补造证据。

## 6. 追踪表与账号表

- **真相**：Ryan Mac 上的 `tracking/tech投递2027.xlsx`（Ryan 会手改）。agent 读写 `.data/state/applications.jsonl` 工作副本；两边各有变更日志，同步时合并，冲突时 Ryan 手改的赢并报告给他。
- **写入方式**：agent（任何环境）不直接写 Excel，只把变更追加到 outbox `.data/state/changes/*.jsonl`（每条带 id / 时间 / 行键 / 列 / 旧值 / 新值 / 来源）。只有 Mac 上的 `code/bin/apply tracker apply-outbox` 原地改那份文件（`local.toml` 设 `tracking.live_excel_write = true`），写完读回核对；写前查 `~$` 锁文件，Excel 开着就不写。**冲突**：Excel 当前格 ≠ 变更的旧值 → 不写，报告给 Ryan（Ryan 手改的赢）。`code/bin/apply tracker pull` 从 Excel 刷新镜像。不在 Excel 旁边放 `.bak`；写前快照放 `paths.history_dir`（默认 Mac 上 `.data/state/history/`，留最近 `tracking.history_keep` 份，默认 30；Ryan 2026-11-27 确认）。命令细节见 `code/docs/MAIL_SYNC.md`。
- **列**（表头第 5 行）：D Company、E link、F Title、G App day、H due、**I jd**、J email、L status、M other info、N Resume PDF、O Resume Word、P Submission Screenshot、Q Application Link。
- N / O / P / I 是相对 `tracking/` 的超链接，指向 `../applications/<年>/<文件夹>/<文件>`（正斜杠，空格写 `%20`）。I 列放该申请 `jd.txt` 的相对链接，不放 JD 全文（Ryan 2026-11-27）。
- **账号表** `tracking/公司账号.xlsx`（D Company、E Email、F PW）：注册成功的账号立刻记进去。**PW 列可以是明文**（Ryan 2026-11-27 确认）；但密码永不出现在日志、报告、聊天或终端输出里。
- ATS 账号邮箱用 `ryanzhou@andrew.cmu.edu`，已有账号复用。共用密码只从环境变量 `WORKDAY_PASSWORD`（或 `APPLY_WORKDAY_PASSWORD_FILE`）读；网站拒绝时用网站推荐的或按其规则生成的强密码，并记入账号表。

## 7. 事实、答案与隐私

- 个人事实唯一来源 `profile/all_info.txt`；不编造，答不了的必填留空标待决定。
- 新定下来的通用答案写进 `FORM_ANSWERS.md`（只写这一处）；只适用于某公司 / 某题的答案注明范围；单份 JD 和申请细节留在运行记录。
- 自愿人口统计等敏感资料只给填表环节用，不进 RAG、简历或写作上下文。
- 密钥（API key、Gmail token、共用密码）不进 repo、不打印、不写日志；各环境自己放。

## 8. 运行环境

- 浏览器在运行环境（云端 VM）里跑，不占 Ryan 的屏幕。回传到 Mac 的只有确认截图、提交的简历和 JD；其他运行产物（录屏、日志、jd_cache）留在运行环境按保留期删除。
- 定时运行：每日邮件同步 9:00 ET（Ryan 2026-11-27 确认；旧的 11:00 / 23:00 已作废）。任何触发器只做「跑这条命令，把结果发给 Ryan」：`cd <project root>; code/bin/apply mail-sync --since-state; relay summary`（只在 `notify` 为 true 时转发；见 `code/docs/MAIL_SYNC.md`）。

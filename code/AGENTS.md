# JobSearch（apply-v2）· 给任何 agent 的入口

这是 Ryan 的自动求职流水线。**不绑定任何一个 agent**：Grok Bot、Codex、Claude Code 或 Ryan 自己在终端里，都按 repo 里的文件工作。规则、口径、状态只写在 repo 里，不靠某个 bot 的 skill、记忆或 routine prompt；bot 侧的 skill 只能指向这里，不能另存一份。

英文总览（流程、目录、git 里有什么 / 本地要自己建什么、硬编码的判定条件在哪、fork 后怎么改）：`code/docs/PROJECT_MAP.md`。

开工前按顺序读：

1. 本文件（布局、文档地图、谁是真相）
2. `code/HANDOFF.md`（当前状态、TODO、待 Ryan 决定的问题）——每次结束工作前更新它
3. 要填表：`rules/FORM_ANSWERS.md` + `rules/WORKFLOW.md`；要改简历：`rules/RESUME.md`；要写邮件 / cover letter：`rules/WRITING.md`
4. 卡住的岗位：`code/docs/RUNBOOK_STUCK_JOB.md`

## 文档地图（一个主题只有一个来源）

| 主题 | 唯一来源 | 谁读 |
|---|---|---|
| 英文项目地图（给 fork 的人 / agent） | `code/docs/PROJECT_MAP.md` | 新 agent、fork 者 |
| 布局、真相归属、可迁移约定 | `code/AGENTS.md`（本文件；根目录的 `AGENTS.md` 只是指向这里） | 所有 agent |
| 当前状态、TODO、待决定 | `code/HANDOFF.md` | 所有 agent；每次收工更新 |
| 填表答案、资格判断 | `rules/FORM_ANSWERS.md` | P1（`runner.py` / `job_runner.py` 整份读进答题模型）、`rules.py` / `answer_planner.py` 的硬编码规则、P2 `eligibility.py` |
| 流程：提交、防重、状态、归档、JD、写表、账号、隐私 | `rules/WORKFLOW.md` | P4、mail_sync、同步命令、所有 agent |
| 简历撰写 / 定制 / 评审 | `rules/RESUME.md` | P3（待建）、改简历的 agent |
| cold email、cover letter | `rules/WRITING.md` | 写作时 |
| 个人事实：身份、教育、实习经历、项目、技能、故事与动机 | `profile/all_info.txt`（不进 git；Ryan 的经历只在这里维护，简历和表单从这里取，不另建记忆文件） | P1、P2、P3、写作 |
| 简历母版清单 | `code/config/templates.json` | P2、P4 |
| 岗位来源 | `code/scraper/config/sources.json` | 抓取器 |
| 本机路径、模型、密钥位置 | `code/config/settings.toml`（默认，相对路径）< `code/config/local.toml`（不进 git；模板 `local.toml.example`）< 环境变量；代码只经 `code/src/apply/config.py` 取，`code/bin/apply config` 查看 | 所有代码 |
| 设计 | `code/docs/P2_DESIGN.md`、`code/docs/P4_ORCHESTRATOR.md`、`code/docs/EMAIL_STATUS_SYNC_DESIGN.md` | 改代码时 |
| 邮件同步 / outbox / 写表命令、定时 prompt | `code/docs/MAIL_SYNC.md` | 定时任务、同步时 |
| 排障 / 平台经验 | `code/docs/RUNBOOK_STUCK_JOB.md`、`code/docs/platforms/{workday,greenhouse,ashby}.md` | 卡住时 |
| 问题与试跑记录 | `code/docs/KNOWN_ISSUES.md`、`code/docs/TRIAL_LOG.md` | 改代码 / 复盘时 |
| 历史（只读参考） | `code/docs/history/`（平台验收 11-10、参考项目评审） | 需要时 |

冲突时：填表答案以 FORM_ANSWERS 为准；个人事实以 all_info 为准；Ryan 的最新决定优先，并立即回写到上表对应的那一个文件。

## 布局（2026-11-28 起；本文件里的路径都相对项目根 `~/Documents/JobSearch`）

项目根就是 git 根。顶层只放 Ryan 会看的文件夹 + `code/`；程序自己写的数据放隐藏的 `.data/`。

| 路径 | 内容 | 进 git |
|---|---|---|
| `tracking/` | Ryan 的记录：`tech投递2027.xlsx`、`公司账号.xlsx` | 否 |
| `applications/<年>/<日期>_<公司>_<job id>/` | 每份已提交申请：简历 PDF/Word、确认截图、`jd.txt`、`meta.json` | 否 |
| `resumes/` | `templates/<key>/` 母版、`tailored/<方向>/<公司>/` 定制版、`consulting/` | 否 |
| `profile/` | `all_info.txt`、`reference/`（外部参考资料） | 否 |
| `rules/` | 规则（见上表） | 是 |
| `archive/` | 迁移来的历史文件，只读：`pc-2026-11/`（旧 PC 流水线存档）、`qiuzhi-2026-11/` + `qiuzhi-2026-11.MANIFEST.tsv`（E:\求职 原始拷贝，待整合） | 否 |
| `code/` | 全部代码：`bin/apply`（CLI）、`src/apply/`、`scraper/`（代码 + `config/`）、`tests/`、`config/`、`docs/`、本文件、`HANDOFF.md`、`README.md`、`requirements.txt`、`pytest.ini`、`.venv/`（不进 git） | 是（`.venv`、`config/local.toml` 除外） |
| `.data/state/` | `applications.jsonl`（追踪表镜像）、`attempts.jsonl`（防重投账本）、`mail_state.json`、`changes/`（写表 outbox，只追加）、`history/`（写 Excel 前的快照，留 30 份） | 否 |
| `.data/runs/` | 运行产物（`p4/`、`mail_sync/`、`cache/`），按保留期清理 | 否 |
| `.data/scraper/` | 抓取器缓存（`source_cache/`、旧 sqlite） | 否 |
| `.data/secrets/` | 本机私密文件（`密码.xlsx`；不打印、不同步到别处、代码不读） | 否 |
| `AGENTS.md`（根） | 只有几行，指向本文件（Codex / Claude 等在 git 根找 AGENTS.md） | 是 |

## 谁是真相

- **Ryan 的 Mac 上这个 repo 是唯一的家**（`~/Documents/JobSearch`）。代码推 GitHub（2026-11-29 起公开仓库，别人可 fork）；数据、Excel、密钥一律不推（见 `.gitignore`）。云端 VM 只是运行环境：拉代码 + 同步数据 → 跑 → 把结果推回。
- **追踪表以 Mac 上的 Excel 为准**；**防重投以 `.data/state/attempts.jsonl` + 追踪表为准**。细则见 `rules/WORKFLOW.md` §6。

## 可迁移约定

- 只用相对项目根（数据）或 `code/`（代码）的路径。机器相关的东西（数据根、密钥位置、浏览器配置、显示器、模型）只放 `code/config/local.toml` 和环境变量。代码里不许再写死路径，一律 `config.path("<键>")` / `config.secret_file("<键>")`。
- 每个操作都能用一条命令跑：`code/bin/apply <命令>`（在项目根运行；= `cd code && PYTHONPATH=src .venv/bin/python -m apply <命令>`；`code/bin/apply help` 列出 run / runs / excel-done / job / fill / p2 / mail-sync / mail-sync-raw / tracker / snapshot / excel-write / metrics / wd-peek / config）。定时任务只写「跑这条命令，把结果发给 Ryan」，可由任何 agent 的 routine 或 Mac 的 launchd 触发。
- 常用：`code/bin/apply mail-sync --since-state [--dry-run]`（每日邮件同步 → outbox + summary JSON）、`code/bin/apply tracker status|pull|apply-outbox`（outbox 只在 Mac 上写进 Excel）、`code/bin/apply run --dry-run --n 3`（P4）。
- 每日邮件同步的 routine prompt 原文：`cd ~/Documents/JobSearch; code/bin/apply mail-sync --since-state; relay summary`（summary 的 `notify` 为 true 才转发 `message`；`needs_input` 非空就按 `code/docs/MAIL_SYNC.md` 的输入适配器只读补抓那个邮箱）。
- 写表一律走 outbox（`.data/state/changes/`），不直接改 Excel。
- 大模型调用走 `answer_planner` 的后端层，换模型只改配置。
- 密钥不进 repo、不打印、不写日志；各环境自己放，repo 只写需要哪些变量。

## 后端模型

答题模型默认 DeepSeek **`deepseek-flash`**（`answer_planner.OpenAIJSONClient`，OpenAI 兼容接口；后端、模型、base_url 在 config `[llm]`，密钥用环境变量 `DEEPSEEK_API_KEY` 或 `[secrets] deepseek_key_file` 指向的文件，`DEEPSEEK_MODEL` 可覆盖模型）。密钥不在聊天、日志或仓库里出现。`APPLY_LLM_BACKEND=openai` 切回 OpenAI `gpt-5.4`（`OPENAI_API_KEY` / `OPENAI_MODEL`）。每岗位的 tokens 与估算费用写在运行目录的 `metrics.json`（`code/src/apply/metrics.py`，按 DeepSeek 官方价格页 2026-11-14 的 deepseek-flash 价格，区分高峰/非高峰），汇总用 `python -m apply.metrics_summary <runs_root>`。

注意：代码和现行文档已不含机器路径（2026-11-27）。`code/docs/TRIAL_LOG.md`、`code/docs/KNOWN_ISSUES.md`、`code/docs/history/` 里的 `E:\` / `/workspace/...` 是历史记录，不是现行路径。

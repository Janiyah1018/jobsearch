# JobSearch（apply-v2）· 给任何 agent 的入口

这是 Ryan 的自动求职流水线。**不绑定任何一个 agent**：Grok Bot、Codex、Claude Code 或 Ryan 自己在终端里，都按这份文件和 repo 里的其他文件工作。规则、口径、状态都只写在 repo 里，不靠某个 bot 的 skill、记忆或 routine prompt。

开工前按顺序读：

1. 本文件（布局、谁是真相、硬规则）
2. `HANDOFF.md`（当前状态、进行中的工作、待 Ryan 决定的问题）——每次结束工作前更新它
3. `memory/FORM_ANSWERS.md`（填表标准答案，唯一来源）
4. 卡住的岗位：`docs/RUNBOOK_STUCK_JOB.md`

## 布局

| 路径 | 内容 | 进 git |
|---|---|---|
| `src/apply/`、`tests/`、`scraper/` | 代码（P1 填表、P2 选岗、P4 编排、mail_sync、抓取器） | 是 |
| `memory/` | 规则：`FORM_ANSWERS.md`（填表）、`WORKFLOW_PREFERENCES.md`、`RESUME_STANDARDS.md`、`COLD_EMAIL_PREFERENCES.md` | 是 |
| `docs/` | 设计、runbook、平台经验；`docs/history/` 是历史记录 | 是 |
| `config/` | 共享配置（`templates.json` 等）；`config/local.toml` 是本机配置，不进 git（模板见 `local.toml.example`） | 除 local.toml 外 |
| `tracking/` | Ryan 的记录：`tech投递2027.xlsx`、`公司账号.xlsx` | 否 |
| `applications/<年>/<日期>_<公司>_<job id>/` | 每份已提交申请一个文件夹：提交的简历、确认截图或收件邮件、`meta.json` | 否 |
| `resumes/templates/<key>/` | 简历母版 PDF + docx；`resumes/tailored/<方向>/<公司>/` 定制版；`resumes/consulting/` | 否 |
| `profile/` | `all_info.txt`（个人事实唯一来源）、`reference/`（简历/ATS 参考资料） | 否 |
| `state/` | agent 工作副本：`applications.jsonl`（追踪表镜像）、`attempts.jsonl`（防重投账本）、`mail_state.json` | 否 |
| `runs/` | 运行产物（截图、日志、metrics），按保留期清理 | 否 |
| `archive/` | 迁移来的历史文件，只读 | 否 |

代码推到 GitHub 私有仓库；数据目录、Excel、密钥一律不推（见 `.gitignore`）。

## 谁是真相

- **Ryan 的 Mac 上这个 repo 是唯一的家**（`~/Documents/work-repo/JobSearch`）。云端 VM 只是运行环境：拉 repo（代码从 GitHub，数据从 Mac 同步）→ 跑 → 把结果推回。
- **追踪表以 Mac 上的 Excel 为准**，Ryan 会手改。agent 读写 `state/applications.jsonl`，两边各有变更日志，同步时合并；冲突时 Ryan 手改的赢，并报告给他。
- **防重投以 `state/attempts.jsonl` + 追踪表为准**。不再扫描某台 VM 上的试跑目录。
- 回传到 Mac 的只有确认截图（和提交的简历）；其他运行产物留在运行环境，过期删除。
- 写追踪表前在运行环境保留一份历史快照；Mac 的数据目录里不放 `.bak` 等备份文件。

## 可迁移约定

- 只用相对 repo 根的路径。机器相关的东西（数据根、密钥位置、浏览器配置、显示器、模型）只放 `config/local.toml` 和环境变量。
- 每个操作都能用一条命令跑（`python -m apply.<模块>`；统一 CLI 见 HANDOFF 的 TODO）。定时任务只写「跑这条命令，把结果发给 Ryan」，可以由任何 agent 的 routine 或 Mac 的 launchd 触发。
- 大模型调用走 `answer_planner` 的后端层，换模型只改配置。
- 密钥不进 repo、不打印、不写日志。各环境自己放，repo 只写需要哪些变量（见 `config/local.toml.example`）。

## 站立规则

- **禁止重复提交**。同一岗位最多点一次 Submit；点过但没有确认页，一律记「未提交」，`resubmit_safe=false`，不再自动重试。
- 状态三分：已提交 / 待决定 / 未提交。追踪表状态列按现有约定写英文 `Applied` 表示已提交。
- 只有雇主页出现明确成功确认（通常还有确认邮件）才写「已提交」。只在提交成功后截确认页，写入 Excel。
- 经历只填三段：PwC（IT Consulting Intern）、SDIC Securities、CMU HCII Research Assistant。Lucina 是个人项目，不是雇主，不写入经历或 Current Company。PwC、SDIC 是过往实习；lab 这条是在职：勾「I currently work here」，结束日期留空。
- 期望薪资：岗位页公布了薪资就用它，区间取最低值（`runner.adopt_jd_pay`）；没公布再按 Levels.fyi / 默认值。
- Current Company / Current Employer 填实验室名 **Augmented Design Capability Studio**（不写 CMU），当前职位 **Research Assistant**（Ryan 2026-11-14 定，`rules.CURRENT_COMPANY` / `CURRENT_TITLE`）。
- 毕业时间必须与当次上传的简历一致：2028 模板填 **2028 年 5 月**、年级 Junior；P2 选用 2029 版 SWE 简历（`SWE\Ryan Zhou Resume.pdf`）时填 **2029 年 6 月**、Sophomore。暑期实习最早入职仍是 2027 年 5 月 1 日。
- 竞业 / NDA / 保密协议类问题：答 **No**。
- 自愿自我认同的退伍军人题：选精确选项 **I AM NOT A VETERAN**，不要选「I IDENTIFY AS A VETERAN…」。
- 「是否使用 AI 填写本表」：留空，标待决定，由 Ryan 本人答。对雇主使用 AI 处理申请、AI 会议记录、AI 匹配的同意题：选择同意 / opt in。
- 验证码一律由 Ryan 在 box 上手动过，不自动重试 Submit。
- 出口管制：国籍 China（2006 年起），永久居留 Guinea-Bissau（2018 年起）；禁运国家：No。年满 18 岁：Yes（2006 年出生）。
- STEM 24 个月 OPT 延期资格：Yes。这与「目前是否在 OPT 期内」不是同一题。
- 专业没有完全对应选项时：先 Machine Learning（或最接近的 ML）；没有 ML 则按 **Statistics > Computer Science > Mathematics** 回退。`src` 已实现（`rules.major_choice`）。
- 「从哪里得知职位」：任何合理选项均可（Job Board / Other / LinkedIn / Indeed）。**不要**选 51 Job、104 Job Bank、Bosszhipin、MOKA 等明显不是来源的网站；Workday 在「Job Board」分组下没有 Other 时，不要选分组里的第一个叶子。
- 通勤 / 居住：现在是否住在通勤范围内、能否通勤、实习期间会不会在当地、愿不愿意搬迁 / 现场办公，对任何城市答 Yes（`src` 已实现）。搬迁补贴题不在此列。
- 下拉没有符合事实的选项时，不选「最接近」/ 第一个 / 唯一一个结果；必填记待决定。
- 成绩单：不上传；必填则其余填完后标待决定，由 Ryan 自己传。
- SSN、出生日期：永不填写；WOTC / 第三方评估问卷标待决定，不自动完成。
- 名字：法定名 LinFeng Zhou；**首选名（preferred first name）一律 Ryan**（Ryan 2026-11-14）。任何名字栏都不写「LinFeng (Ryan) Zhou」；Workday「I have a preferred name」勾选，Preferred Name 下的 First Name 填 Ryan（`rules.name_field_kind`）。
- 雇主 canary 词（例如 "Marigold"）不得出现在答案里。

## Excel 与账号

- 追踪表 `tracking/tech投递2027.xlsx`、账号表 `tracking/公司账号.xlsx` 只在 Ryan 的 Mac 上原地写（经同步命令），写完读回核对。只把**已提交**的岗位写入追踪表。写前检查 Excel 是否开着（`~$` 锁文件），开着就不写。
- N 列（Resume PDF）、P 列（Submission Screenshot）、O 列（Resume Word）是相对 `tracking/` 的链接，指向 `../applications/<年>/<日期>_<公司>_<job id>/<文件>`（正斜杠，空格写 `%20`）。
- `公司账号.xlsx` 的密码列（PW）不得出现在日志、报告或终端里。
- ATS 账号邮箱用 `ryanzhou@andrew.cmu.edu`。共用密码只从环境变量 `WORKDAY_PASSWORD` 或 `APPLY_WORKDAY_PASSWORD_FILE` 指向的文件读取，永远不打印。网站拒绝该密码时，用网站推荐或按规则生成的密码，并记入 `公司账号.xlsx`。

## 后端模型

答题模型默认 DeepSeek **`deepseek-flash`**（`answer_planner.OpenAIJSONClient`，OpenAI 兼容接口，`base_url=https://api.deepseek.com`，密钥环境变量 `DEEPSEEK_API_KEY`，可用 `DEEPSEEK_MODEL` 覆盖）。密钥不在聊天、日志或仓库里出现。`APPLY_LLM_BACKEND=openai` 切回 OpenAI `gpt-5.4`（`OPENAI_API_KEY` / `OPENAI_MODEL`）。每岗位的 tokens 与估算费用写在运行目录的 `metrics.json`（`src/apply/metrics.py`，按 DeepSeek 官方价格页 2026-11-14 的 deepseek-flash 价格，区分高峰/非高峰），汇总用 `python -m apply.metrics_summary <runs_root>`。


## 文档索引

| 文件 | 内容 |
|---|---|
| `HANDOFF.md` | 当前状态、TODO、待决定问题（活文档） |
| `docs/RUNBOOK_STUCK_JOB.md` | 卡住岗位排查手册 |
| `docs/P4_ORCHESTRATOR.md` | 一条命令跑完整流程（scrape → P2 → 选岗 → P1 → 归档 → 写表） |
| `docs/EMAIL_STATUS_SYNC_DESIGN.md` | 邮件状态同步 |
| `docs/P2_DESIGN.md` | P2 选岗设计 |
| `docs/platforms/` | Workday / Greenhouse / Ashby 经验 |
| `docs/KNOWN_ISSUES.md`、`docs/TRIAL_LOG.md` | 待修问题、试跑记录 |
| `docs/history/` | 进度、清理、旧同步流程等历史记录（部分已过时） |

注意：`docs/` 和 `memory/FORM_ANSWERS.md` 里仍有旧 Windows 路径（`E:\自动投递工作流v2\...`）和 box 路径（`/workspace/...`），是迁移前的写法；以本文件的布局为准，逐步更新中（见 HANDOFF）。

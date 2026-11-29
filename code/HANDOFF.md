# HANDOFF（活文档）

任何 agent 接手先读 `AGENTS.md`，再读本文件。结束一段工作前更新「当前状态」和「TODO」。时间一律 ET（America/New_York）。

## 当前状态（2026-11-27）

- 已从旧 Windows 电脑（`E:\自动投递工作流v2`、`E:\求职\简历\Tech`）迁到 Ryan 的 Mac：`~/Documents/JobSearch`（唯一的家，分支 `main`；2026-11-28 去掉中间的 `work-repo` 层）。Ryan 已在 Mac 上安装 Microsoft Office，代码推 GitHub 私有仓库 `RyanZhou123232/jobsearch`。Grok Bot 的 VM 上有一份运行用的克隆（`/workspace/migration-staging/jobsearch`，含数据目录副本）。
- 2026-11-28 目录重排（Ryan 批准）：顶层只剩 `tracking/ applications/ resumes/ profile/ rules/ archive/ code/`。代码全部进 `code/`（`git mv`，历史保留；CLI 改为 `code/bin/apply`，venv 在 `code/.venv`，本机配置在 `code/config/local.toml`）；程序数据进隐藏的 `.data/`（`state/`→`.data/state/`、`runs/`→`.data/runs/`、`local-secrets/`→`.data/secrets/`、`scraper/state/`→`.data/scraper/`）；`inbox/qiuzhi-2026-11*` 并入 `archive/`。`paths.data_root` 默认 `..`（code 的上一级），`config.code_root()` / `config.project_root()`。根目录留一个几行的 `AGENTS.md` 指向 `code/AGENTS.md`。
- 2026-11-27 路径 / 配置重构完成：代码不再写死任何机器路径，全部经 `code/src/apply/config.py`（`code/config/settings.toml` < `code/config/local.toml` < 环境变量）；简历母版只在 `code/config/templates.json`；统一 CLI `code/bin/apply <命令>`（`python -m apply`）。VM 上 `.venv` 已重建，P4 dry-run（`code/bin/apply run --dry-run --n 3`）在新路径跑通。
- 数据已按新结构重组：70 份已提交申请 → `applications/2026/...`；追踪表 N/O/P 链接已改指向新文件夹（暂存副本，PC 原件未改）。
- 每日邮件同步已在新结构重建（2026-11-27）：`code/bin/apply mail-sync --since-state` → outbox `.data/state/changes/` + summary JSON；`code/bin/apply tracker apply-outbox` 只在 Mac 写 Excel（Mac 的 `local.toml` 已设 `live_excel_write = true`，venv 已建）。box 上 11-27 08:55 起的增量 dry-run：andrew 29 封、旧邮箱 52 封（输入适配器），无下一轮、无变更。当天试跑把 CMU Activities Board 的 Carnival 音乐会通知误判成 strip 拒信（已修，见下）。定时触发器还没建；Ryan 已定每天 9:00 ET；prompt 见 `code/docs/MAIL_SYNC.md`。
- 迁移期间不要写 PC 上的 Excel，也不要跑 `--submit`。
- 2026-11-27 文档清理：规则统一到 `rules/`（FORM_ANSWERS / WORKFLOW / RESUME / WRITING），文档地图见 `AGENTS.md`。

## 数据来源与校验

- PC 拷贝：332 个文件，PC 端 SHA256 清单与 VM 端逐个一致。密钥文件（`state\gmail-token.json`、`state\openai-key.txt`）未拷。
- 简历母版以 `E:\求职\简历\Tech` 为准（与 P2 在用的 PDF 一致）；`E:\自动投递工作流v2\resumes\Tech` 顶层的 DataEngineer 旧版放进 `archive/pc-2026-11/v2-stale-templates/`。
- `profile/all_info.txt` 用 VM 上较新的版本（含 2026-11-09 加的 GitHub）；PC 那份放 `archive/pc-2026-11/reference-doc/all info.pc-stale.txt`。
- `.data/state/attempts.jsonl`（527 行，165 个去重 URL）从 VM 的试跑目录和 `runs/` 回填，与 `orchestrate.Ledger` 的结果逐项一致；`.data/state/applications.jsonl` 是追踪表 117 行的镜像。

## 已决定（2026-11-27，已写进 rules/）

- JD 逐岗保存为 `applications/.../jd.txt`，追踪表 I 列（`jd`）链到它（`rules/WORKFLOW.md` §5–6）。旧申请没有 JD，不补。
- `公司账号.xlsx` 的 PW 列可以明文；仍不得打印 / 写日志。删除了旧「密码不放明文 Excel」。
- 年级跟简历模板：2028 → Junior，2029 → Sophomore（FORM_ANSWERS）。删除了旧「当前实际年级为 sophomore」。
- 账号表第 7 行 futu 邮箱 `gamil` → `gmail`（暂存副本已改；PC 原件未改）。
- 追踪表 I 列放 `jd.txt` 的相对链接（不放全文）（Ryan 2026-11-27 t11）。
- 资格：明确排除 F-1/CPT/OPT，或要求公民 / U.S. person / 安全许可 / ITAR / 绿卡 → 不投；只写「不提供 sponsorship」不拦（Ryan 2026-11-27 确认，已在 FORM_ANSWERS）。
- 薪资：JD 有数字用 JD（区间取最低）；没有就 Levels.fyi / Glassdoor 中位数，再没有 SWE/AI $30/h、Data $25/h，不再转待决定（Ryan 2026-11-27 确认，FORM_ANSWERS；`profile/all_info.txt` 的旧薪资句已同步改）。
- 个人事实（身份、教育、经历、项目、技能、故事）只在 `profile/all_info.txt` 维护；2026-11-27 已去掉其中与 rules/ 冲突的旧规则（年级、薪资、流程条目）。
- Censys 未匹配简历、追踪表第 15 行空公司名：不处理。
- `E:\求职` 剩余内容（consulting、工作记录、简历\Consulting、旧 xlsx）已拷进 `archive/qiuzhi-2026-11/`（SHA 清单 `archive/qiuzhi-2026-11.MANIFEST.tsv`；2026-11-28 从 `inbox/` 挪过来，清单里的相对路径不变）；`密码.xlsx` 在 `.data/secrets/`。待整合。

## 待 Ryan 决定

1. `resumes/templates/SWE-2028/Ryan Zhou swe.docx` 是推断的（v2 里和 2028 PDF 放在一起的旧 docx），需确认。
2. 第 53（Vestwell）、54（Cloudflare）行 P 列在 PC 上本来就没有截图，现在链接指向该申请文件夹。
3. （已定，2026-11-27）每天邮件扫描 9:00 ET。
4. （已定，2026-11-27）写 Excel 前的快照放 Mac 的 `.data/state/history/`，保留最近 30 份（`tracking.history_keep = 30`）。

## TODO（按顺序）

迁移：
- [x] 把暂存 repo（含数据目录）拷到 Mac，校验 SHA（2026-11-27）。
- [x] Mac 上 `git` 设置 remote，推 GitHub 私有仓库（RyanZhou123232/jobsearch），`.gitignore` 生效（2026-11-27）。
- [x] 重建 VM 运行环境（`.venv`、Playwright chromium），相关单测 + 一次 P4 dry-run 在新路径跑通（2026-11-27）。全套 `code/tests/unit`（约 21 分钟）还没在新路径跑过。
- [x] 重建每日邮件扫描命令（`code/bin/apply mail-sync`，2026-11-27）；outbox + `tracker pull/status/apply-outbox`；旧邮箱无 token → 输入适配器（`--input` / `--need-bodies`）。
- [x] Mac 同步 + 推 GitHub（HEAD 当时 cef46dd）、`local.toml` 打开 `live_excel_write`、Mac 建 venv（Python 3.9.6 + tomli）、`apply-outbox --dry-run`（队列为空，2026-11-27）。
- [ ] 建每日 9:00 ET 邮件扫描触发器（prompt：`cd <project root>; code/bin/apply mail-sync --since-state; relay summary`）。
- [ ] box 和 Mac 之间 `applications/`、`tracking/` 的文件同步方式（现在靠手工传；box 的 Excel 是副本，只读）。

代码重构：
- [x] 路径集中到 `code/src/apply/config.py`（2026-11-27）：`excel_paths`、`p2/selector`、`orchestrate`、`mail_sync/{snapshot,pipeline,state,accounts}`、`job_runner`、`email_codes`、`answer_planner`、`browser`、`runner`、`p4_excel`、集成测试、`code/scraper/config/runtime.json` 都改读配置；`excel_paths` 只剩兼容壳。新键见 `code/config/settings.toml`，`code/bin/apply config` 打印解析结果。
- [x] `all_info` 默认 `profile/all_info.txt`；`FORM_ANSWERS` 默认 `rules/FORM_ANSWERS.md`（config `paths.form_answers`）。
- [x] 模板定义只留 `code/config/templates.json`（加了 `p2_key` / `direction` / `role_category` / `tailored_family`、`default_for_direction`、`swe_by_grad_year`）；`apply/templates.py` 读它，P2 的模板文本由 PDF 自动抽取到 `.data/runs/cache/template_text/`。`selector.TEMPLATES` / `orchestrate.TEMPLATES` 由清单生成；定制版公司列表扫描 `resumes/tailored/<family>/`。`grad_year_from_pdf` 按清单判断（新路径 SWE-2029 → 2029）。
- [x] 防重投：`orchestrate.Ledger(attempts=...)` 读 `.data/state/attempts.jsonl`；submit 模式每个点过 Submit / 已提交 / 未确认的岗位追加一行 `submit_attempted`。仍扫描 `.data/runs/p4/` 下的 job.json；旧试跑目录只在 `paths.legacy_ledger_roots` 配置了才扫（默认空）。
- [x] 统一 CLI：`code/src/apply/cli.py` + `python -m apply` + `code/bin/apply`（自动用 repo 的 `.venv`）。
- [x] DeepSeek key 也支持文件（`[secrets] deepseek_key_file`，环境变量优先）。
- [x] Excel 实写开关：config `tracking.live_excel_write`（默认 false，所有机器只暂存 `pc_stage/`；Mac 同步命令做好后在 Mac 的 `local.toml` 打开）。
- [x] 单测隔离：`code/tests/unit/conftest.py` 让单测忽略本机 `local.toml` 和真实追踪表。
- [x] 归档：`orchestrate.archive_submitted` 写 `applications/<年>/<日期>_<公司>_<id>/`（简历、确认截图或邮件、`jd.txt`、`meta.json`），链接指向它（2026-11-27）。
- [x] 写表：outbox（`.data/state/changes/`）+ `code/bin/apply tracker apply-outbox`（Mac 原地写、读回、写前快照、查 `~$` 锁）+ `tracker pull`（2026-11-27）。邮件状态（L/M）和 JD 链接（I）已走 outbox。
- [x] 新提交岗位的追加行改走 outbox（`ROW` + `ACCOUNT` + `I`，2026-11-28）；P4 只把申请文件夹暂存在 `.data/runs/p4/<run>/pc_stage/archive/applications/`，拷到 Mac 的 `applications/` 后跑 `code/bin/apply tracker apply-outbox`。`p4_excel` 只剩旧 PC 手工流程用。
- [x] 冲突：Excel 当前格 ≠ 变更旧值 → 跳过并报告（Ryan 赢）；`tracker pull` 报告已冲突的待写变更（2026-11-27）。
- [ ] 以后加 `sync`（outbox → Mac Excel）等命令时登记到 `code/src/apply/cli.py`；`requirements.txt` 以后换 pyproject（可选 console script）。
- [x] `code/scraper/config/runtime.json` 改成相对 scraper 根的路径（现在是 `code/scraper`，所以 `../../tracking/...`），去掉 PowerShell 路径。
- [x] 现行文档（P4_ORCHESTRATOR、P2_DESIGN、RUNBOOK、EMAIL_STATUS_SYNC_DESIGN、platforms/workday、README、AGENTS）改成配置键 / repo 相对路径；`TRIAL_LOG`、`KNOWN_ISSUES`、`code/docs/history/` 是历史记录，保留原路径。P4 文档 §5（PC 手工写表）标为旧流程，等 Mac 同步命令取代。
- [ ] Grok skill「Job application form answers」改成只指向 `rules/FORM_ANSWERS.md`（不再另存一份答案）。
- [ ] 全套 `code/tests/unit` 在新路径跑一遍（约 21 分钟，需要时再跑）。
- [x] JD 归档：提交成功后从 `.data/runs/p4/jd_cache`（没有就现抓）写 `jd.txt`（首行 URL + 抓取时间）和 `meta.json`（`jd_saved`、`jd_source`），并入队 I 列链接变更；镜像有 `jd` 字段（2026-11-27）。
- [x] P2 非美国过滤：标题里的地区（`UK & NL`、`EMEA`、`DTUK` 等）也拦，`Remote` 不算美国（DEPT 漏网，2026-11-27）。
- [x] 邮件规则误伤修复（2026-11-27）：单独的 “Unfortunately” 不再算拒信（要有求职语境）；公司名必须整词匹配（“Snow Strippers” 不再配到 tracker 的 strip）；校园/群发（tartanconnect 等）无强公司证据时当噪音。
- [ ] `code/scraper/src/workflow.py` 旧主流程：`relevant_facts` 已改读 `profile/all_info.txt`；`:329` 仍读 `reference doc/resume * rules.txt`，另有 `memory/RESUME_STANDARDS.md`、`.cursor/rules/resume-standards.mdc`（都已不存在）。P3 实现时改读 `rules/RESUME.md`，旧主流程删掉。
- [ ] 运行产物保留期：截图/录屏 30 天，`jd_cache` 去重为一份，`mail_state.json` 的已处理 ID 只留窗口内的。

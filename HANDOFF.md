# HANDOFF（活文档）

任何 agent 接手先读 `AGENTS.md`，再读本文件。结束一段工作前更新「当前状态」和「TODO」。时间一律 ET（America/New_York）。

## 当前状态（2026-11-27）

- 正在从旧 Windows 电脑（`E:\自动投递工作流v2`、`E:\求职\简历\Tech`）迁移到 Ryan 的 Mac：`~/Documents/work-repo/JobSearch`。
- 本 repo 目前在 Grok Bot 的 VM 暂存区组装（`/workspace/migration-staging/jobsearch`，分支 `portable-layout`），**还没拷到 Mac、还没推 GitHub**。
- 数据已按新结构重组：70 份已提交申请 → `applications/2026/...`；追踪表 N/O/P 链接已改指向新文件夹（暂存副本，PC 原件未改）。
- 旧 bot 的每日邮件扫描已暂停，没有未写入的变更。迁移完成后在新结构里重建（命令 + 任意触发器）。
- 迁移期间不要写 PC 上的 Excel，也不要跑 `--submit`。
- 2026-11-27 文档清理：规则统一到 `rules/`（FORM_ANSWERS / WORKFLOW / RESUME / WRITING），文档地图见 `AGENTS.md`。

## 数据来源与校验

- PC 拷贝：332 个文件，PC 端 SHA256 清单与 VM 端逐个一致。密钥文件（`state\gmail-token.json`、`state\openai-key.txt`）未拷。
- 简历母版以 `E:\求职\简历\Tech` 为准（与 P2 在用的 PDF 一致）；`E:\自动投递工作流v2\resumes\Tech` 顶层的 DataEngineer 旧版放进 `archive/pc-2026-11/v2-stale-templates/`。
- `profile/all_info.txt` 用 VM 上较新的版本（含 2026-11-09 加的 GitHub）；PC 那份放 `archive/pc-2026-11/reference-doc/all info.pc-stale.txt`。
- `state/attempts.jsonl`（527 行，165 个去重 URL）从 VM 的试跑目录和 `runs/` 回填，与 `orchestrate.Ledger` 的结果逐项一致；`state/applications.jsonl` 是追踪表 117 行的镜像。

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
- `E:\求职` 剩余内容（consulting、工作记录、简历\Consulting、旧 xlsx）已拷进 `inbox/qiuzhi-2026-11/`（SHA 清单 `inbox/qiuzhi-2026-11.MANIFEST.tsv`）；`密码.xlsx` 在 `local-secrets/`。待整合。

## 待 Ryan 决定

1. `resumes/templates/SWE-2028/Ryan Zhou swe.docx` 是推断的（v2 里和 2028 PDF 放在一起的旧 docx），需确认。
2. 第 53（Vestwell）、54（Cloudflare）行 P 列在 PC 上本来就没有截图，现在链接指向该申请文件夹。
3. 定时运行时间（旧 11:00 / 23:00 已作废）。

## TODO（按顺序）

迁移：
- [ ] Ryan 看过后，把本暂存 repo（含数据目录）拷到 Mac，校验 SHA。
- [ ] Mac 上 `git` 设置 remote，推 GitHub 私有仓库（RyanZhou123232），确认 `.gitignore` 生效（数据、Excel、local.toml 不推）。
- [ ] 重建 VM 运行环境（`.venv`、Playwright），在新路径跑 `pytest tests/unit` 和一次 P4 dry-run，选岗结果与迁移前一致。
- [ ] 重建每日邮件扫描（命令 + 触发器），恢复写表。

代码重构（还没做；现在代码仍按旧路径工作）：
- [ ] 路径集中到一个模块（读 `config/local.toml` + 环境变量）。硬编码位置：`src/apply/excel_paths.py:10`（`E:\自动投递工作流v2`）、`src/apply/p2/selector.py:14`（`E:\求职\简历\Tech`）、`src/apply/orchestrate.py:39-42`（`/workspace/realtest`、`/workspace/apply-demo`）、`src/apply/orchestrate.py:778`（旧 tracker_snapshot.xlsx）、`src/apply/mail_sync/snapshot.py:18`、`src/apply/job_runner.py:27`、`src/apply/email_codes.py:21`、`src/apply/answer_planner.py:21`、`src/apply/browser.py:19`。
- [ ] `all info` 默认路径 `reference doc/all info.txt`（`runner.py:556`、`orchestrate.py:801`、`job_runner.py:67`）改为 `profile/all_info.txt`。
- [ ] 模板定义只留 `config/templates.json`：删 `p2/selector.py:16-27` 和 `orchestrate.py:59-66` 的两套硬编码；模板文本由 PDF 自动抽取，不再手写 `text/*.txt`。
- [ ] 防重投：`orchestrate.Ledger` 改读 `state/attempts.jsonl` + 追踪表镜像，不再 rglob 试跑目录；新的尝试追加写入 attempts.jsonl。
- [ ] 归档：`orchestrate.archive_submitted` 改为写 `applications/<年>/<日期>_<公司>_<id>/`，链接指向它。
- [ ] 写表：outbox + 一条同步命令（box 生成变更 → Mac 应用 → 读回镜像），取代 `pc_stage` + Temp 手工流程；写前查 `~$` 锁文件。
- [ ] 变更日志合并：Mac 手改 vs agent 写入，冲突时 Ryan 赢并报告。
- [ ] 统一 CLI（如 `apply run`、`apply sync`、`apply sync-mail`）；`requirements.txt` 已加，后续换 pyproject。
- [ ] DeepSeek key 也支持文件路径（现在只读环境变量）。
- [ ] `scraper/config/runtime.json` 里是旧 Windows 路径（只被旧 `workflow.py` 主流程用，P4 只调 `fetch_source/parse_feed`）。
- [ ] 文档里的 `E:\` 和 `/workspace/` 路径逐步改成 repo 相对路径；Grok skill「Job application form answers」改成只指向 `rules/FORM_ANSWERS.md`（不再另存一份答案）。
- [ ] JD 归档：`orchestrate.archive_submitted` 把 P2 抓到的 JD 写成 `jd.txt`（首行 URL + 抓取日期），`meta.json` 的 `jd_saved=true`；写表时填 I 列链接；`state/applications.jsonl` 镜像加 `jd` 字段。
- [ ] `scraper/src/workflow.py:307,327-329`（旧主流程）仍读 `reference doc/*.txt`、`memory/RESUME_STANDARDS.md`、`.cursor/rules/resume-standards.mdc`（都已不存在）；P3 实现时改读 `rules/RESUME.md`，旧主流程删掉。
- [ ] 运行产物保留期：截图/录屏 30 天，`jd_cache` 去重为一份，`mail_state.json` 的已处理 ID 只留窗口内的。

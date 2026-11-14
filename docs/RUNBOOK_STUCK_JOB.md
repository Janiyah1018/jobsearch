# 卡住岗位排查手册（RUNBOOK_STUCK_JOB）

适用于任何接手的编码 agent（Grok Bot、Claude Code、Codex）：P1 某个岗位结果是 `PENDING`（待决定）或 `FAILED` / `LOGIN_REQUIRED` / `CAPTCHA` / `UNCONFIRMED`（未提交）时，按下面顺序做。开始前先读 `AGENTS.md`（站立规则）和 `memory/FORM_ANSWERS.md`（标准答案）。时间一律写 America/New_York（ET）。

## 0. 硬规则（任何一步都不能破）

1. **同一岗位最多点一次 Submit。** 运行目录里有 `run/submit.attempted` 就表示点过：不论结果，**永远不再运行这个岗位**（`apply.job_runner` 会直接拒绝）。点了但没看到确认页 / 确认邮件 = `UNCONFIRMED` = 未提交，**不重试**，交给 Ryan。
2. **不重复投递。** 跑之前查 tracker（`tech投递2027.xlsx`，`--tracker` 参数会按 URL key / 职位编号 / 公司+职位查重）和运行目录锁。tracker 里已有的岗位不再开申请表。
3. **只有 Submit 的唯一通道能点 Submit**：`SubmitGuard.click_submit()`，前面必须是项目级 `final_gate` 通过。不要写绕过它的脚本，不要手动点 Review 页上的按钮，不要改 `submit_guard.py` / `final_gate.py` 来「放行」。
4. **交给 Ryan、不代答的东西**：验证码（图片/勾选框，一律不尝试）；「是否用 AI 填写本申请」；all info / FORM_ANSWERS 没覆盖的必答题（新题、需要个人事实或态度的题）；求职信、成绩单、SSN、出生日期、WOTC 问卷。绝不编造、绝不替他回答。邮件验证码可以自动从 Gmail 读。
5. **密钥**：永远不要打印、记录、写入共用密码（box：`/home/box/.secrets/apply-v2/workday-password.txt`）或 `DEEPSEEK_API_KEY` 的值。只写路径 / 变量名。`公司账号.xlsx` 的 PW 列也不输出。
6. **旧项目** `E:\自动投递工作` 只读，永远不碰。
7. **Excel**：只在 Ryan 电脑上原地改 `E:\自动投递工作流v2\tracking\tech投递2027.xlsx` / `公司账号.xlsx`，不拷贝、不备份（无 `.bak`），写完读回核对；tracker 只写**已提交**（状态 `Applied`），N 列是相对路径 `../resumes/Tech/<Dir>/<Company>/<Job title> - <job id>/Ryan%20Zhou%20Resume.pdf`。细节见 `SYNC_README.md`。
8. **同步代码到电脑**：原地覆盖、SHA256 核对、不留 `.bak`、不同步 tests；暂存在 `C:\Users\HUAWEI\AppData\Local\Temp`，`Copy-Item -Force` 后删暂存。

## 1. 证据在哪里

每个岗位一个目录 `<job-dir>`（试跑 2：`/workspace/realtest/e2e-2026-11-14/p1/NN-公司/`）：

| 文件 | 内容 |
|---|---|
| `result.json` | 最后一次运行的完整 `RunResult`：`status`、`reason`、`errors`、`gate_problems`、`pending_items`、`filled`（每个字段每次尝试的填写值 / 读回 / `ok` / `note`，`stale=true` 表示页面已翻走的迟到失败）、`pages`、`stuck_fallback`、`final_url`。 |
| `run/metrics.json` | 耗时、LLM 请求数、tokens、费用、`outcome`、`gate_problems`、`errors`（最后 10 条）、`stuck_fallback`（次数 / 成功前进数 / 记录）、`late_advances`、`intervention`、`previous_runs`（同目录的历次结果）。 |
| `run/*.png` | `pending-stepN.png`（停下时）、`stuck-stepN.png`（步骤翻不过去）、`debug-failed.png` 等；成功才有 `submission-confirmation.png/.json`。 |
| `run/submit.attempted`、`run/submit_guard_log.json` | Submit 锁和点击记录。存在即「点过」。 |
| `account.json` | 本次新建的 ATS 账号（不含密码值）。 |
| 批次时间线 | `p1/timeline.log`、`p1/jobNN.log`（标准输出）。 |
| 汇总 | `python -m apply.metrics_summary <runs_root> --out <dir>` → `summary.json/csv`（自己完成 / 接手后完成 / 待 Ryan / 未提交）。 |

## 2. 判断原因（五类）

先看 `metrics.json` 的 `outcome` + `reason` + `gate_problems`，再看 `result.json` 里 `ok=false` 的 `filled` 条目和截图。

| 类别 | 典型信号 | 处理 |
|---|---|---|
| **A. 需要 Ryan 拍板的题** | `pending_items` 里有 AI 使用题、读研意向这类没定过的题、求职信、成绩单、薪资争议 | 不修代码。把题目原文、可选项、截图路径整理给 Ryan；他答了以后把答案写进 `FORM_ANSWERS.md`（以及规则代码），再按第 5 步重跑。 |
| **B. 验证码 / 反爬** | `status=CAPTCHA` / `BLOCKED`，截图有 reCAPTCHA / hCaptcha / DataDome | 不尝试。记待 Ryan；若 Submit 已点（有锁），只能 Ryan 在 box 上手动处理。 |
| **C. 未知必答题** | `pending_items` 的 reason 是 "required field still empty"、"question not answered by the planner or a standing rule"、模型标 pending | 看 all info / FORM_ANSWERS 有没有能直接推出的事实：有 → 写规则（第 4 步）；没有 → 归 A 类问 Ryan。 |
| **D. 平台问题（Workday 等）** | 填写 `note` 是 Timeout / intercepts pointer events、`gate_problems` 里是已经填好的字段、`did not advance`、`Create Account did not go through`、维护页 / VPS 错误、`late_advances>0` | 先只读查看草稿（第 3 步）确认页面真实状态。属于暂时性（维护、慢）→ 直接重跑；可复现的控件问题 → 修 `workday.py` 等，并加 mock 用例。 |
| **E. 代码 / 规则错误** | 答案明显错（首选名、来源 51 Job、专业、退伍军人、通勤 No、地点重复）、门禁误判 | 修 `rules.py` / `answer_planner.py` / `final_gate.py`，加单测。 |

`UNCONFIRMED`（点了 Submit 没确认）不属于以上任何一类的「可修复」：查邮箱和 Candidate Home 是否其实已提交；不论如何都**不重跑**，结果告诉 Ryan。

## 3. 安全的诊断手段

- **只读查看草稿**（Workday，什么都不点）：
  `python -m apply.wd_peek <Candidate Home 或岗位 URL> /tmp/peek.png --json /tmp/peek.json`
  读出当前步骤所有字段的值、分组标题（`group`）、错误，并截全页图。
- **诊断用干跑**（`submit=False`，填完所有步骤，到 Review / 最后一页就停，绝不点 Submit）：
  `python -m apply.job_runner --url <URL> --resume <PDF> --role-category SWE|AI|DATA --job-dir <新的诊断目录> --company <C> --title <T> --tracker <tracker.xlsx>`
  - 用**新的** `--job-dir`（例如 `p1_diagnostics/NN-xxx`），不要和正式运行目录混在一起，免得指标重复计算。
  - 有 `submit.attempted` 的岗位 job_runner 会拒绝；这类岗位只能用 wd_peek 只读查看。
  - 需要看下拉 / prompt 的全部选项时，可以在诊断脚本里包一层 `WorkdayFiller._pick_one` 打印选项（参考 `/workspace/realtest/e2e-2026-11-14/p1/inspect_job.py`），仍然 `submit=False`。
- 浏览器：box 上 `DISPLAY=:2` 有界面 Chrome，持久配置 `/home/box/.apply-v2-profile`（`APPLY_PROFILE_DIR` 可覆盖）。同一时间只跑一个会话。

## 4. 怎么修：规则还是代码

- **答案口径**（某类题该怎么答）→ `memory/FORM_ANSWERS.md` + `src/apply/rules.py`（识别题目的正则 / 取值）+ `answer_planner._standing_answers` 或 `enforce`（强制执行）。只靠提示词不算修好。
- **控件 / 平台行为**（点不到、chip 读不出、翻页慢、账号页）→ `src/apply/workday.py`（或 `form_filler.py` / `runner.py`）。要通用，不要按公司名写分支。
- **门禁误判** → `src/apply/final_gate.py`，但只能让「确实已经填好」的情况通过（例：换了 key 的重填、页面已翻走的迟到失败），不能放宽成忽略失败。
- 每个修复都要加测试：纯规则放 `tests/unit/test_*.py`；Workday 控件行为在 `tests/unit/mock_forms/workday_mock.html` 加一个查询参数开关，再在 `test_workday*.py` 用 `_run(tmp_path, "&开关=1")` 跑。
- 跑全套：`cd /workspace/apply-v2 && .venv/bin/python -m pytest -q tests/unit`（Workday mock 用例较慢，约 10–15 分钟）。全绿才提交；提交信息写清楚证据（公司、日期、现象）。

### 卡住页兜底（自动，已内置）

Workday 某一步正常重试（`MAX_RETRIES=3`）后仍翻不过去时，`stuck_fallback.py` 会再调一次 deepseek-flash：给它当前页的结构化快照（标题、页面错误、必填但空的字段、带错误的字段、上次失败的填写），让它只对这些阻塞字段提出修正。修正照样经过 `enforce` 的全部规则；不能改待 Ryan 的题；planner 没答过、规则也不覆盖的题一律变 pending；不写新的长文本；它本身不点任何按钮，翻页仍走原来的 Save and Continue（先检查 `on_review()`），Submit 仍只有 SubmitGuard。每步最多 1 次、每岗位最多 3 次，记录在 `result.json` / `metrics.json` 的 `stuck_fallback`。`APPLY_STUCK_FALLBACK=0` 可关闭。兜底没解决时结果是 FAILED（截图 `stuck-stepN.png`）或 PENDING，按本手册继续排查。

## 5. 重跑（标准驱动）

- 只用 `python -m apply.job_runner ...`（或批次驱动 `/workspace/realtest/e2e-2026-11-14/p1/run_job.py <rank>`，逻辑相同），不要为单个公司写 `run_*.py`。
- **正式提交**（`--submit`）只用于 Ryan 已批准投递的岗位，并且：没有 `submit.attempted`、tracker 里没有同一岗位、诊断时发现的问题已修好并有测试。
- 同一 `--job-dir` 重跑会把上一次的结果移进 `metrics.json` 的 `previous_runs`，保留已标的 `intervention`。
- Workday 每周六 02:00–05:00 ET 例行维护（Cloudflare 521 / 维护页），这段时间不跑。

## 6. 记录

1. 接手过的岗位标记介入方式（汇总看板按它分「自己完成 / 接手后完成」）：
   ```python
   from apply import metrics
   metrics.set_intervention(Path("<job-dir>/run"), "code_fix_rerun", "一句话：原因 + 修复提交号")
   ```
   常用 kind：`rerun`（直接重跑）、`code_fix_rerun`、`diagnose_rule_fix_rerun`、`ryan_answer_rerun`、`manual_fix`。
2. `docs/TRIAL_LOG.md`：岗位、平台、结果、提交时间（ET）、接手原因。
3. `docs/KNOWN_ISSUES.md`：新问题（现象、证据路径、是否已修 + 提交号）。`docs/PROGRESS.md`：做到哪一步、待同步文件清单。
4. 已提交的岗位：确认截图归档，按第 0 条第 7 点写 Excel；新账号写 `公司账号.xlsx`。

## 7. 在 Ryan 电脑上运行（Claude Code / Codex 用）

- 项目：`E:\自动投递工作流v2`。Python 3.11+；`python -m venv .venv`，`.venv\Scripts\pip install playwright openai pypdf tzdata`，`.venv\Scripts\python -m playwright install chromium`（或用系统 Chrome）。`tzdata` 是 Windows 上 `zoneinfo` 必需的（`mail_sync` 用 America/New_York）。
- 环境变量：`DEEPSEEK_API_KEY`（答题模型；`APPLY_LLM_BACKEND=openai` 才用 `OPENAI_API_KEY`）、`PYTHONPATH=src`。
- Workday 共用密码：放在电脑上的一个只有 Ryan 账户可读的文件里（建议 `%USERPROFILE%\.secrets\apply-v2\workday-password.txt`），设 `APPLY_WORKDAY_PASSWORD_FILE` 指向它；或直接设 `WORKDAY_PASSWORD`。不要放进项目目录、不要提交、不要打印。
- Gmail（读验证码 / 验证链接 / 状态同步）：token 文件路径用 `APPLY_GMAIL_TOKEN_FILE` 指定，只读权限。
- all info：`APPLY_ALL_INFO` 指向 Ryan 的 `all info.txt`（默认 `<项目>\reference doc\all info.txt`）。
- tracker 查重：`--tracker E:\自动投递工作流v2\tracking\tech投递2027.xlsx`（只读）。
- 运行目录、截图都在 `--job-dir` 下；浏览器配置用 `APPLY_PROFILE_DIR` 指向电脑上的独立 Chrome 配置，不要用 Ryan 日常的配置。

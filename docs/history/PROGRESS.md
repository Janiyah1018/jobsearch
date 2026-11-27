# 解冻改代码进度（checkpoint）

基线：`1e4d183`（item 1 之前）。items 1–9 期间电脑离线；2026-11-14 01:50 ET 起一次性同步（见「C 同步」）。每完成一项：跑单元测试 → 提交 → 更新本文件 → 同步 `src/` 与 `docs/` 到电脑（SHA256 核对，不留 `.bak`，不同步 tests）。

| 项 | 对应 KNOWN_ISSUES | 状态 | 提交 | 同步到电脑 |
|---|---|---|---|---|
| 1 唯一受保护的 Submit 通道 | #4 | 完成，165 passed | `19cdac7` | 已同步 2026-11-14（SHA256 一致） |
| 2 项目级最终门禁（按步骤+标签） | #3、#7（部分） | 完成，175 passed | `f809808` | 已同步 2026-11-14（SHA256 一致） |
| 3 Workday「得知来源」选项 | #2 | 完成，相关用例全过 | `6467f43` | 已同步 2026-11-14（SHA256 一致） |
| 4 专业回退 + 退伍军人精确选项 | #1、#5 | 完成，178 passed | `d6be190` | 已同步 2026-11-14（SHA256 一致） |
| 5 多出的空白经历条：删除而不崩溃 | #6 | 完成，全套 179 passed | `cbfbd51` | 已同步 2026-11-14（SHA256 一致） |
| 6 翻页前必填扫描（新快照、按经历块） | #7 部分 | 完成，全套 186 passed | `796382d` | 已同步 2026-11-14（SHA256 一致） |
| 7 规则：通勤 Yes、竞业/NDA No、无「最接近」回退、FORM_ANSWERS | AGENTS 待写回项 | 完成，全套 186 passed | `0028775` | 已同步 2026-11-14（SHA256 一致） |
| 8 DeepSeek 后端 `deepseek-flash` | 后端决定 | 完成，烟雾调用 1 次成功 | `f4a643b` | 已同步 2026-11-14（SHA256 一致） |
| 9 P2 资格判断 | #10、#11、#12 | 完成，P2 用例全过，198 份缓存 JD 回归 | `5bb34e4` | 已同步 2026-11-14（SHA256 一致） |
| A 当前公司/职位 = Augmented Design Capability Studio / Research Assistant | Ryan 决定 | 完成，171 passed（非浏览器子集） | `2f1fadc` | 已同步 2026-11-14（SHA256 一致） |
| B 每岗位 metrics.json + 汇总 summary.json/csv | 本轮测试需求 | 完成，全套 195 passed | `6b2fef8` | 已同步 2026-11-14（SHA256 一致） |
| W1 Workday 答案质量（名字 Ryan/LinFeng、区号 chip、地点偏好） | #17 | 完成 | `f23a3f8` | 见下 |
| W2 Workday 翻页稳健性 | #18 | 完成 | `debb2a7` | 见下 |
| W3 卡住页兜底 stuck_fallback | #19 | 完成 | `b5dde73`、`b9fdbb9` | 见下 |
| W4 RUNBOOK_STUCK_JOB + job_runner + wd_peek | Ryan 要求 | 完成 | `6aadfb2` | 见下 |

## Item 1 — 唯一 Submit 通道（KNOWN_ISSUES #4）

- 新增 `src/apply/submit_guard.py`：`SubmitGuard.click_submit()` 是全项目唯一能点最终 Submit 的地方。条件：门禁刚批准（一次性，120 秒过期）、`submit.attempted` 锁不存在、按钮选择器恰好匹配 1 个。锁在点击**之前**写入，点击中途崩溃也算「已点」。邮件验证码后的第二次点击只允许一次（`continuation=True`）。日志写入 `submit_guard_log.json`。
- `rules.UNCONFIRMED`：点过 Submit 但没看到确认 → 「未提交」，`resubmit_safe=False`，永不自动重试。
- `workday.py`：每次点页脚按钮前用 `on_review()` 重新判断是否已在 Review（进度条当前步、`h2` 为 Review、或按钮文字为 Submit）；是则交给 `_submit_review()`（门禁 → guard → 等确认 URL `/jobTasks/completed/application` 或确认文案，默认 45 秒）。重试循环不再可能直接点 Submit（Dow Jones 事故路径）。
- `runner.py`：通用翻页器的 Submit 也走 guard；非最终页上唯一按钮是 Submit 时不点；Workday 崩溃时若已点过记 UNCONFIRMED。
- 测试：`tests/unit/test_submit_guard.py`（guard 单测 + Workday mock：Review 仍显示 Self Identify 时不经门禁绝不点；门禁通过只点一次；无确认 → UNCONFIRMED 且同一岗位目录再跑被锁拦下）。mock 增加 `stale=1`、`noconfirm=1`。
- Playwright Chromium 现已在 `~/.cache/ms-playwright/chromium-1254`，单元测试全部能跑（KNOWN_ISSUES #9 已不复现）。

## Item 2 — 项目级最终门禁（KNOWN_ISSUES #3，#7 部分）

- 新增 `src/apply/final_gate.py`：每次 Submit 之前（通用翻页器和 Workday Review 都会跑），在调用方的 `confirm_submit` **之前**先跑，不再依赖各个 `run_*.py` 自己写门禁。
- 答案按「步骤（Workday）或页码 + 标签 + key」保留，Workday 每步重用 `wd0`… 不会再把第 1 步的失败覆盖掉；同一步内以最后一次尝试为准。
- 拦截条件：任何步骤还有必填的待决定项；任何字段最后一次填写 `ok=False`。拦下记 PENDING，原因写入 `res.errors` 和 `res.gate_problems`。
- #7 里「LLM 对没见过的必填题作答」尚未单独识别（无法可靠区分「已知题」），仍靠规划器把缺事实的必填题标 pending；这一部分留待后续。
- 测试：`tests/unit/test_final_gate.py`（NVIDIA 同 key 覆盖场景等 5 条）。

## Item 3 — Workday「得知来源」（KNOWN_ISSUES #2）

- `rules.is_bad_source()`：51 Job、104 Job Bank、Bosszhipin/Boss直聘、MOKA、智联、猎聘、拉勾、前程无忧 永不选。`source_answer()` 跳过这些；没有 Job board / Other / 求职网站选项时，LinkedIn 也算合理答案（按 AGENTS.md）。
- `rules.source_leaf()`：进入「Job Board」这类分组后，按 通用 Other / Job Board 叶子 > LinkedIn > Indeed 选；找不到安全叶子就退出，不再选第一个叶子。
- `WorkdayFiller._prompt_source()`：覆盖打在 Workday 填充路径上。依次尝试规划值、Job Board、LinkedIn、Indeed、Other；若最终 chip 是禁选来源或什么都没选上，记 `ok=False`，item 2 的最终门禁会拦下，不会提交。
- 测试：`test_source_jobsite.py` 新增 2 条（原「只有 LinkedIn 时返回 None」改为返回 LinkedIn，符合后来的口径）；Workday mock 新增 `src51=1`（分组叶子前三个是 51 Job / 104 / Bosszhipin），`test_workday.py` 验证选 Indeed 并只提交一次。

## Item 4 — 专业回退与退伍军人（KNOWN_ISSUES #1、#5）

- `rules.major_choice()`：精确 Statistics & Machine Learning（或同时含 Statistics 与 ML 的写法）> Machine Learning > Statistics > Computer Science > Mathematics；同一类里选最短（最通用）的一项。`major_next()` 给可搜索下拉框逐级换搜索词。`major_value_ok()` 放宽为这条链上的值。
- 规划器：有选项时直接按链选；没有选项时先填 Machine Learning，由填充器逐级回退（通用 `form_filler` 和 Workday `_prompt` 都改了）；有选项但链上一个都没有时记待决定，不再硬填 Machine Learning。
- 退伍军人：`rules.not_veteran_option()` 只认 `I AM NOT A VETERAN`（或 `No, I am not a veteran`），含 identify 的一律不选；没有这一项而模型选了「identify as a veteran / I am a veteran」时，必填记待决定、选填跳过。
- 测试：`test_rules.py` 2 条、`test_github_transcript.py`（专业用例按新口径更新 + 退伍军人 1 条）、Workday mock `noml=1`（无 ML → Statistics，提交一次）。

## Item 5 — 空白工作经历条（KNOWN_ISSUES #6）

- `workday.trim_blank_entries()`：`setup_entries` 补齐后，扫描编号大于目标数（经历 3、教育 1）的面板；所有文本框、textarea 为空、没有 chip、没有勾选的才删除。非空的多余面板只记一条说明、留在原处，交给该步的必填检查和最终门禁（不再 `RuntimeError` 整次崩溃）。
- 测试：Workday mock `dupadd=1`（第 3 次 Add 时多出一个空白「Work Experience 4」），验证被删掉、经历恰好 PwC / SDIC / CMU HCII、只提交一次。全套单元测试 179 passed（11 分 38 秒）。

> 21:47 ET 左右 box 被恢复过一次：`.venv`、`runs/`、Playwright 浏览器缓存丢失，本文件的 item 5 记录也丢了（已补写）。已重建 `.venv`（pytest、playwright、openai、openpyxl、pypdf）并重装 Playwright Chromium。

## Item 6 — 翻页前必填扫描（KNOWN_ISSUES #7 部分）

- 通用翻页器：每次点 Next 前用刚读的页面快照找「必填且为空、又不在待决定里」的字段；还有重试次数就带着缺项重新规划，否则逐项记待决定（字段名前带所在经历块，如 `Work Experience 2: Job Title`）并停下，不翻页。
- Workday：填完一步后重新 `read_step()`，同样检查本步所有必填（含每条经历 / 教育块），缺了先重试、最后记待决定，不点 Save and Continue。
- 同时去掉 Workday 多选框里的「最接近」回退：搜索后只剩一个不匹配的结果不再选它；分组里没有匹配叶子时不再选 Other 或第一个叶子（来源题、专业题有各自的规则）。
- 测试：mock `extrareq=1`（第一步多一个规划器填不了的必填框）→ PENDING、0 次提交、不离开第一步；`_field_desc` 带经历块名。

## Item 7 — 规则修正 + FORM_ANSWERS.md

- `rules.is_commute_question()`：现在是否住在通勤范围 / 能否通勤 / 每周到办公室 / 实习期间是否在当地 / 是否愿意搬迁 / 能否现场办公 → 任何城市都答 Yes（选项、勾选框；填空题只在问句是 Yes/No 句式时填 Yes）。搬迁补贴类、问「住哪个城市」的不算。
- `rules.is_restrictive_covenant_question()`：是否受 non-compete / non-solicit / NDA / confidentiality agreement / restrictive covenant 约束 → No。「是否愿意签 NDA」类不算。
- 规划器提示词第 5 条：没有符合事实的选项时，必填记待决定、选填跳过，不选「最接近」/ 第一个 / 唯一一个选项。
- `memory/FORM_ANSWERS.md`：通勤三条合并为「任何城市 Yes」（取代只有 Pittsburgh 才 Yes）；新增竞业/NDA、退伍军人精确选项、不选最接近选项三条。
- 测试：`tests/unit/test_rules_item7.py`（Mountain View 通勤、Enova「local to Chicago」、搬迁、Bedrock 每周 5 天到岗、竞业、NDA 及两类反例）。

## Item 8 — DeepSeek 后端

- `answer_planner.OpenAIJSONClient` 默认 `APPLY_LLM_BACKEND=deepseek`：`base_url=https://api.deepseek.com`、密钥 `DEEPSEEK_API_KEY`、模型 `deepseek-flash`（可用 `DEEPSEEK_MODEL` 改）。DeepSeek 不传 `reasoning_effort`；缓存命中读 `prompt_cache_hit_tokens`。没设单价时 `est_cost_usd` 为空，不再按 gpt-5.4 价格误算。`APPLY_LLM_BACKEND=openai` 仍可切回 gpt-5.4。
- 烟雾测试（2026-11-13 约 22:10 ET）：1 次调用，返回 `{"ok": true}`，63 输入 + 22 输出 token，0.9 秒。没有做和 gpt-5.4 的对比测试（按 Ryan 的要求）。
- 测试：`tests/unit/test_llm_backend.py`（默认后端 / base_url / 缺密钥报错 / 仍可选 OpenAI；不发网络请求）。

## Item 9 — P2 资格判断（KNOWN_ISSUES #10–#12）

- F-1 / OPT / CPT 在「不赞助」句子里被点名（如 Addepar「without requiring ... sponsorship (e.g. H-1B, F-1/OPT)」、CVS「sponsorship not available ... This includes ... CPT, OPT, and F-1」）→ 不合格。笼统的「不赞助签证」仍只打标。
- 非暑期岗位：JD 写明只能现场（「remote or hybrid work will not be considered」「100% onsite」「fully on-site」「no remote」）时不再被当成远程（Vital Lyfe）。
- 标题含 Product / Program / Project Manager、Product Owner、APM、PM 的岗位不合格（`eligibility.check` 和 `p2/run.py` 预过滤都加了）。
- 回归：对 `/workspace/realtest/p2/jd_cache/` 198 份缓存 JD 新旧对比，只有 7 份结果变化，全部是预期的：CVS Health 4 份、Vital Lyfe Spring 2027、DriveWealth AI CAP PM、另一份 AI Product Manager - MBA Intern。
- 测试：`tests/unit/test_p2_eligibility_item9.py`。

## 同步到电脑（`E:\自动投递工作流v2`）— 已于 2026-11-14 完成

只同步生产代码和文档，不同步 tests；原地覆盖，不留 `.bak`，SHA256 逐个核对，用完删暂存。相对基线 `1e4d183` 有变化的文件：

- `AGENTS.md`、`docs/AGENTS.md`、`docs/KNOWN_ISSUES.md`、`docs/PROGRESS.md`
- `memory/FORM_ANSWERS.md`
- `src/apply/answer_planner.py`、`src/apply/final_gate.py`（新）、`src/apply/form_filler.py`、`src/apply/rules.py`、`src/apply/runner.py`、`src/apply/submit_guard.py`（新）、`src/apply/workday.py`
- `src/apply/p2/eligibility.py`、`src/apply/p2/run.py`
- A/B 新增：`src/apply/metrics.py`、`src/apply/metrics_summary.py`

电脑上运行需要的环境变量：`DEEPSEEK_API_KEY`（若在电脑上跑 P1）。


## A — 当前公司 / 职位（Ryan 2026-11-14）

- `rules.CURRENT_COMPANY = "Augmented Design Capability Studio"`（CMU HCII 的 lab），`CURRENT_TITLE = "Research Assistant"`。`sanitize_employer_value(current=True)` 只保留含 Augmented Design 的值，其余一律改成 lab 名；`is_current_title_question()` / `current_title_value()` 负责 Current title 文本框。
- `answer_planner` 规则 13 同步；FORM_ANSWERS.md、AGENTS.md「Current Company」待决项已关闭。
- 未改：Workday 经历块里 HCII 这一条的「I currently work here」仍不勾（与 Ryan 仍在 lab 不一致，待确认）。

## B — 每岗位指标（metrics.json）与汇总

- `src/apply/metrics.py`：`runner.done()` 在每个岗位运行目录写 `metrics.json`：开始/结束时间、耗时、模型、LLM 请求次数、每次请求的 input/cached/output tokens 与估算费用、合计、`pricing_source`、结果（Ryan 状态 + 原因 + 待决定项）、是否点过 Submit、经过的页面、`intervention`（默认 `none`）。写失败不影响投递（try/except）。重跑同一目录时保留已标的 intervention，旧结果进 `previous_runs`。
- `metrics.set_intervention(run_dir, kind, note)`：Grok Bot 接手 / Ryan 手动处理后标记。
- 价格：DeepSeek 官方 https://api-docs.deepseek.com/quick_start/pricing（2026-11-14 读取）`deepseek-flash` 每百万 tokens：缓存命中 0.003/0.006、未命中 0.15/0.30、输出 0.60/1.20 美元（非高峰/高峰；高峰 = 周一至五 UTC 01–04、06–10）。思考模式默认开，输出 tokens 含推理。
- `python -m apply.metrics_summary <runs_root> [--out DIR]` → `summary.json` + `summary.csv`（utf-8-sig）：自己完成 / 接手后完成 / 待 Ryan（PENDING、READY_TO_SUBMIT、CAPTCHA、LOGIN_REQUIRED）/ 未提交，合计 tokens、费用、耗时中位数。
- 无行为变化。测试：`tests/unit/test_metrics.py`；Workday 全流程用例断言 `metrics.json`。

## C 同步（2026-11-14）

- 16 个文件覆盖到 `E:\自动投递工作流v2`（不含 tests），无 `.bak`，逐个 SHA256 与盒子一致，暂存目录已删。
- 注意：电脑上的 `memory/FORM_ANSWERS.md`（11-10 版，7885 字节）比盒子基线旧，已被盒子版本（含之后所有规则 + A）覆盖。

## D — P2 候选（2026-11-14，供 P1 投 15 个）

- 目录 `/workspace/realtest/e2e-2026-11-14/`：`scraper/discover_fresh.py`（Ryan 的 `workflow.fetch_source/parse_feed`，10 个 feed 路径，Lever 在解析时剔除）→ `feed_jobs.json`（按新到旧）→ 取 ≤3 天 → `run_p2.sh`（`apply.p2.run`，每公司 90 天最多 2 个，ATS = greenhouse/ashby/workday，API key 置空）→ `make_list.py` → `candidate_list.json/.md`。
- 全程脚本，0 次 LLM 调用。自查只标记不删除。
- 结果：10 个 feed 路径共 6540 行；≤3 天 801 行只排出 25 个，所以放宽到 ≤7 天：1247 行 → 预筛 184 → 拿到 JD 75 → 合格 41 → 每公司上限后排出 33 个（`candidate_list.md`）。
- 109 个抓取失败里 108 个是 Workday：2026-11-14 01:20 ET 起所有 `*.myworkdayjobs.com` 返回 Cloudflare 521，盒子和电脑都一样，是 Workday 每周六 02:00–05:00 ET 的例行维护。维护结束后重跑 `run_p2_7d.sh` + `make_list.py` 就能把这些 Workday 岗位补进来（P1 投 Workday 也要等维护结束）。
- 顺手修了 P2（`ae2e92c`）：同一个岗位被两个 feed 列出、标题略有不同时，以前会排两次（SharkNinja、Vital Lyfe）；现在按规范化 URL 去重。已同步到电脑。

## 试跑 2（2026-11-14，P1 投 15 个，Ryan 01:46 ET 批准）

- 驱动：`/workspace/realtest/e2e-2026-11-14/p1/run_job.py <rank>`，通用、不分公司，只调 `src`（`build_context` → `AnswerPlanner`（deepseek-flash）→ `run_application(submit=True)`，Gmail 只读收验证码/验证链接，Workday 用共用密码文件、新账号只记到 `account.json`，不写 Excel）。每岗位 `NN-公司/run/metrics.json` + `result.json`；时间线 `p1/timeline.log`。
- Greenhouse/Ashby 10 个（02:12 ET 前全部处理）：#2 #3 #4 #5 #6 #9 #14 #18 #20 #21 全部已提交；#3、#4 是代码修复后重跑（`metrics.set_intervention` 已标）。
- 本轮修复：`1c10067`（lab 在职 + 岗位页薪资）、`69571e4`（残疾题不是专业题）、final_gate 换 key 抵消。见 KNOWN_ISSUES #13/#14。
- Workday 5 个（#1 #10 #13 #15 #16）等周六维护结束（约 05:00 ET）后跑。
- 恢复状态：已提交的不再跑（各目录有 `submit.attempted`，驱动会拒绝）。未跑的按上面编号顺序 `python run_job.py <rank>`。
- 检查点 02:40 ET：Greenhouse/Ashby 10 个已提交。#1 Vanderlande 02:34 那次被跳到 Workday 维护页，什么都没填、没点（无 `submit.attempted`），已移到 `01-vanderlande/maintenance-attempt-0234/`，视为未跑。`p1/wait_workday.sh` 每 15 分钟探测一次，全部恢复后依次跑 `run_job.py 1 10 13 15 16`，然后 `python -m apply.metrics_summary p1 --out p1`、`python collect_batch.py`（只收集，不写 Excel）。
- 检查点 03:28 ET：wd12 恢复后跑了 #10 SWIB（接手：诊断 + CIS 规则 + 重跑 → 已提交）、#13 / #16 Salesforce（待 Ryan：问是否打算读研究生 Yes/No/Maybe/TBD，all info 里没有，不代答）。wd3 03:22 恢复；#1 Vanderlande 第一次 PENDING（第 1 步第 3 轮填写在页面已前进时超时，最终闸门拦住，没点 Submit），只读查看草稿后用标准驱动重跑（03:26 开始）。之后跑 #15。诊断目录移到 `e2e-2026-11-14/p1_diagnostics/`，不计入汇总。`767dd1c`：没调 LLM 的运行费用记 0，汇总合计包含所有尝试。待同步到电脑：CIS 规则、`62c2ac5`、postgrad 规则、`767dd1c`、PROGRESS（电脑离线时先不同步）。
- 结果（04:00 ET 前）：15 个里 13 个已提交（自己完成 9：#2 #5 #6 #9 #14 #15 #18 #20 #21；接手后完成 4：#1 #3 #4 #10），2 个待 Ryan（#13 #16 Salesforce，读研意向题）。合计 72 次 LLM 请求、约 109 万 tokens（87% 缓存命中）、约 $0.082（不含诊断 dry run $0.003）。`p1/summary.json/csv`；Excel 行已收集在 `p1/batch_tracker_rows.json`（13 行）+ `batch_account_rows.json`（4 个 Workday 账号），未写 Excel。Samsung 账号回调没触发，已手工记，`f7313af` 修了。
- 03:55 ET：全量单测 205 通过（C6）。电脑当时离线，同步推迟。
- 13:13 / 13:18 ET：Ryan 把两份 Salesforce 的读研意向定为 No 后，#13 AI Research Incubator 与 #16 Applied AI Strategy & Research 均经 SubmitGuard 各点一次并确认（`/jobTasks/completed/application`，文案 Application Submitted）。#13 提交 13:13:09 ET；#16 提交 13:18:08 ET，确认弹窗可见。偏好地点 1/2/3 改为互不相同（San Francisco/Palo Alto、Chicago/Naperville、New York City）；#16 签证 F-1 (CPT)。途中修了：读研意向规则（`6a38dcf`）、已填专业被失败重开覆盖（`d0aadf6`）、已显示答案的下拉不再重开（`d13ff51`）、快照已有目标值则不重填（`5517100`）。intervention 记为 `ryan_answer_rerun`。
- 试跑 2 结束：15/15 已提交（自己完成 9：#2 #5 #6 #9 #14 #15 #18 #20 #21；接手后完成 6：#1 #3 #4 #10 #13 #16）。合计含所有尝试：99 次 LLM、约 136 万 input / 121 万 cached / 14.4 万 output tokens，约 $0.113，总耗时 3202.8 秒，中位数 112.4 秒。`p1/summary.json/csv`；Excel 行在 `p1/batch_tracker_rows.json`（15 行，Samsung 标题双空格已改成单空格）+ `batch_account_rows.json`（4 个 Workday 账号），**仍未写入** `E:\自动投递工作流v2\tracking\`。归档已收集到 `p1/archive/`。
- 2026-11-14 13:50–13:52 ET 电脑上线后已同步并写 Excel（SHA256 与盒子一致，无 `.bak`，暂存已删；未改 `E:\自动投递工作`）：
  - 覆盖 10 个文件（`cfae724`..`9a39806`，不含 tests）：`src/apply/{rules,answer_planner,final_gate,workday,metrics,metrics_summary}.py`、`memory/FORM_ANSWERS.md`、`docs/{PROGRESS,KNOWN_ISSUES,TRIAL_LOG}.md`。
  - `p1/archive/` 30 个文件拷入 `resumes\Tech\...` 与 `runs\`，逐个 SHA256 一致。
  - `tech投递2027.xlsx` 追加第 88–102 行（15 行 Applied，先查重无重复；N 列为相对路径且目标 PDF 存在）。Samsung 标题为单空格。
  - `公司账号.xlsx` 追加第 23–26 行：Vanderlande、State of Wisconsin Investment Board、Salesforce、Samsung（邮箱 ryanzhou@andrew.cmu.edu；密码未出现在日志里）。读回核对通过。

## 邮件状态同步（2026-11-14）

- 新增 `src/apply/mail_sync/`：从 Gmail 同步申请状态到 tracker（只改 L/M）。最终规则见 `docs/EMAIL_STATUS_SYNC_DESIGN.md`。报告优先列出 Offer / Interview / OA。
- 首次全量（andrew + 旧邮箱 `zhouryan63@gmail.com`，窗口 `after:2026/10/26`）已跑完并写入 Excel。花费约 $0.046。进入下一轮：OA 1（Netic r50）；面试 0；Offer 0。
- 修了两处匹配：短名 `FUTU` 不再误匹配 `future`；职位季节/年份不再被剥掉（Genius Winter ≠ Summer）；「Google Meet」不当成雇主 Google。
- Excel 首次写入时，空 L/M 自闭合格的替换正则吞掉了同行 N/O/Q，已恢复并修好（见设计文档）。
- 公司别名：`CATL` = `宁德时代`，`FUTU` = `富途`。防诈骗套话「Unfortunately… scammers」不再判为拒信。
- Ryan 已批准 4 条原复核确认信（Duolingo r23、宁德时代 r51、FUTU r8 备注、Greystar r49），在本次提交并同步代码之后写入 Excel。其余复核项见 `KNOWN_ISSUES.md`，未写。
- `runs/mail_state.json` 与邮件快照不提交。

## Workday 自主性（2026-11-14，Ryan 批准「ok」）

- W1 `f23a3f8`：名字规则（Preferred First = Ryan，Legal First = LinFeng，不写 "LinFeng (Ryan) Zhou"）；chip 读取去重、国家/区号别名匹配；地点偏好 1/2/3 识别泛化且互不重复。薪资区间取最小值（`1c10067`）、读研意向 No（`6a38dcf`）此前已完成。
- W2 `debb2a7`：晚翻页（stale 失败不进门禁）、Create Account 无反应重试、弹层关闭、chip/选项等待。
- W3 `b5dde73`：`src/apply/stuck_fallback.py`，见 KNOWN_ISSUES #19。metrics.json 新增 `stuck_fallback`、`late_advances`、`gate_problems`、`errors`。
- W3 补丁 `b9fdbb9`：兜底没有提出修复时不再直接 FAILED，回到翻页前扫描，必填空着就 PENDING 交 Ryan。
- W4 `6aadfb2`：`docs/RUNBOOK_STUCK_JOB.md`（AGENTS 已链接）、`python -m apply.job_runner`（默认干跑）、`python -m apply.wd_peek`（只读）。
- 本轮没有提交任何申请，也没有做真实 Workday 干跑。
- 同步到电脑（不含 tests，SHA256 核对）：`src/apply/{rules,answer_planner,form_reader,workday,final_gate,runner,metrics,stuck_fallback,job_runner,wd_peek}.py`、`memory/FORM_ANSWERS.md`、`AGENTS.md`、`docs/{AGENTS,RUNBOOK_STUCK_JOB,KNOWN_ISSUES,PROGRESS}.md`、`docs/platforms/workday.md`。

## P2 资格判断修正 + 试跑 3（2026-11-14 晚，Ryan「ok」）

- [x] P2 修正 `f9b3d2c`：在读 MS/PhD 才可投（含 "graduate degree"、"M.S. or PhD"；BS/MS/PhD、Bachelor's or Master's、PhD preferred、「本科生也会考虑」仍合格并加 flag）；加拿大等非美国地点（省份缩写、城市、"eligible to work in Canada"；Ontario, CA / London, KY 等美国地名不误伤）；出口管制「岗位需接触受管制信息」/ 仅限美国公民或绿卡 / 需取得 clearance 或出口许可（"may require" 只是 flag）。证据：`/workspace/realtest/e2e-2026-11-15/p2_fix/`（260 份缓存 JD 前后对比；试跑 2 候选重跑去掉 8 个：原定 6 个 + Salesforce AI Research Incubator（试跑 2 已提交，JD 要求在读研究生）+ REGENT Mission；Category Labs #30 JD 写明本科生也考虑，保留并加 flag）。
- [ ] 试跑 3：目录 `/workspace/realtest/e2e-2026-11-15/`（进度见下方 checkpoint）
- [x] 试跑 3 P2：`/workspace/realtest/e2e-2026-11-15/`，新抓 6561 行（≤7 天 1225），预过滤 162，拉 JD 144，合格 59，排出 40（`candidate_list.json/md`）。P2 自查又补 3 条通用规则（`ad1…` 见 git log：Amgen 已毕业本科+在读硕士、CACI/Motorola「obtain and maintain clearance」、Valeo Year-Round、RTX "requires a U.S. Person"、弯引号）+ rank 同公司同职位只留一个。
- [ ] 试跑 3 P1：驱动 `p1/run_job.py <rank>`（调用 `apply.job_runner --submit`），批次 `p1/run_batch.sh`，时间线 `p1/timeline.log`。中断后：看 timeline.log 最后一行；有 `run/submit.attempted` 的岗位绝不再跑。

### 检查点 2026-11-14 18:25 ET（试跑 3 P1）
- 首批 15 个跑完：已提交 9（含 Atrium 邮件核实）；待 Ryan：Apache(#4 药检)、Arch(#11 Hispanic)、BMS(#15 政府调查问题)；需介入：Panera(#3)、HPE(#6)、T-Mobile(#7，修复后已提交)。
- 新修复：fe8b083 Hispanic 问题不再推断；03de643 Workday 搜索结果等待（专业回落 Mathematics 的根因）、技能标签部分可选、"undergraduate university/major" 不再被当成毕业日期。
- 下一步：Panera 重跑（进行中）→ HPE dry 诊断（dry-06）→ HPE 提交 → 汇总/归档/同步/Excel/Page。

### 检查点 2026-11-14 18:45 ET（试跑 3 收尾）
- 15 个全部尝试：已提交 11（自主 8：Arcesium、Highmark、Entegris、CMU、Vizient、Camping World ×2、T-Mobile Data Product；接入后 3：Panera、T-Mobile T-Ads、Atrium〔邮件核实〕），待 Ryan 4（Apache、HPE、Arch、BMS），失败 0。Workday 7/14 自主（试跑 2 为 1/5）。
- 费用 $0.100 / 102 次请求 / 56.3 分钟（诊断 dry run 另 $0.0115 / 9 次）。stuck_fallback 2 次、成功 0。
- 汇总 `e2e-2026-11-15/p1/summary.json|csv`；Page：https://cursor.com/canvas/store-074e6c02-1cb4-4d21-b7de-05a071d5c6b7/9027a954-a588-41de-882f-ef16a4212c85
- Excel 已原地写入：tracker 第 103–113 行，公司账号第 27–36 行；归档 22 个文件已复制到电脑。
- 待办：4 个待 Ryan 的题；专业回落 Mathematics 根因（KNOWN_ISSUES #23）；WOTC 重罪题口径（#24）。

### 检查点 2026-11-14 19:10 ET（试跑 3 全部提交）
- Ryan 回答后 4 个待定全部提交（Apache 18:55、HPE 18:57、Arch 18:59、BMS 19:03）。15/15 已提交：自主 8、接入后 7。
- 规则：敏感背景题 No、药检 Yes、Hispanic No（`a7a70a4`）；专业宽松匹配 + 空列表等待 + 草稿弱专业重选。
- Excel tracker 第 114–117 行；账号无新增（10 个已在第 27–36 行）。

### 2026-11-15 00:10 ET：stuck_fallback 修正
- 试跑 3 的 2 次兜底失败原因：HPE 文本框「显示有值但未提交」被填写器当作已填跳过；T-Mobile 规则值 May 2028 不在 Yes/No 选项里却覆盖了模型的正确答案。修正见 KNOWN_ISSUES #19。
- 改动：`src/apply/stuck_fallback.py`、`src/apply/workday.py`（`already_has_value` 遇错误不跳过、retype 按键输入）、`src/apply/answer_planner.py`（`PlannedAction.mode`）；测试 `tests/unit/test_stuck_fallback.py` 9 个通过。离线重放 `e2e-2026-11-15/fallback_replay/`。
- 未同步电脑（离线），待同步上面 3 个 src 文件和 docs/KNOWN_ISSUES.md、docs/PROGRESS.md。

### 2026-11-15 00:55 ET：试跑 4（5 个 Workday）
- 5/5 已提交（自主 3：Tapestry、Cisco、Motorola；接入后 2：HUB、GM〔邮件核实〕）。stuck_fallback 1 次 1 成功；retype 未触发。
- 修复 `311f042`、`85015f8`、`4c065f3`、`e37c265`、`dded460`（KNOWN_ISSUES #27–#31）。
- 43b82b4 的 5 个文件已同步到电脑（SHA256 一致）。电脑随后离线：待同步 `src/apply/rules.py`、`answer_planner.py`、`workday.py`、`email_codes.py`、`docs/KNOWN_ISSUES.md`、`docs/PROGRESS.md`、`docs/TRIAL_LOG.md`；待写 Excel（`e2e-2026-11-16/pc_stage/`：tracker 5 行、账号 5 行、归档 zip）。

### 2026-11-16 13:05 ET：P4 编排器（`apply.orchestrate`）
- 一条命令串起 抓取 → P2（0 LLM）→ 选前 N（去重、90 天每公司 2 个、审查标记）→ P1（job_runner）→ 归档 → Excel（电脑上直接写，否则 `pc_stage/` 暂存，`apply.p4_excel` 在电脑上写）→ 快照 → 汇总。默认干跑。
- 输出 `runs/p4/<run_id>/run.json`、`jobs.json`、`summary.md`，追加 `runs/p4/index.jsonl`。说明与 schema：`docs/P4_ORCHESTRATOR.md`。
- 干跑 `20261116-130435-plan`：新抓 6382 行 → 7 天内 1181 → 去掉历史尝试后 1086 → P2 合格 12、排序 8 → 选 6（Cigna、Entegris 因 CPT/OPT 排除措辞跳过）。0 次 LLM。

# 解冻改代码进度（checkpoint）

基线：`1e4d183`（item 1 之前）。电脑 LAPTOP-8FD3GGJG 本轮一直离线，所有同步待做，清单见文末「待同步」。每完成一项：跑单元测试 → 提交 → 更新本文件 → 同步 `src/` 与 `docs/` 到电脑（SHA256 核对，不留 `.bak`，不同步 tests）。

| 项 | 对应 KNOWN_ISSUES | 状态 | 提交 | 同步到电脑 |
|---|---|---|---|---|
| 1 唯一受保护的 Submit 通道 | #4 | 完成，165 passed | `19cdac7` | 待同步（电脑离线） |
| 2 项目级最终门禁（按步骤+标签） | #3、#7（部分） | 完成，175 passed | `f809808` | 待同步（电脑离线） |
| 3 Workday「得知来源」选项 | #2 | 完成，相关用例全过 | `6467f43` | 待同步（电脑离线） |
| 4 专业回退 + 退伍军人精确选项 | #1、#5 | 完成，178 passed | `d6be190` | 待同步（电脑离线） |
| 5 多出的空白经历条：删除而不崩溃 | #6 | 完成，全套 179 passed | `cbfbd51` | 待同步（电脑离线） |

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

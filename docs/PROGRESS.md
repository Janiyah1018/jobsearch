# 解冻改代码进度（checkpoint）

基线：`1e4d183`（item 1 之前）。每完成一项：跑单元测试 → 提交 → 更新本文件 → 同步 `src/` 与 `docs/` 到电脑（SHA256 核对，不留 `.bak`，不同步 tests）。

| 项 | 对应 KNOWN_ISSUES | 状态 | 提交 | 同步到电脑 |
|---|---|---|---|---|
| 1 唯一受保护的 Submit 通道 | #4 | 完成，165 passed | `19cdac7` | 待同步（电脑离线） |

## Item 1 — 唯一 Submit 通道（KNOWN_ISSUES #4）

- 新增 `src/apply/submit_guard.py`：`SubmitGuard.click_submit()` 是全项目唯一能点最终 Submit 的地方。条件：门禁刚批准（一次性，120 秒过期）、`submit.attempted` 锁不存在、按钮选择器恰好匹配 1 个。锁在点击**之前**写入，点击中途崩溃也算「已点」。邮件验证码后的第二次点击只允许一次（`continuation=True`）。日志写入 `submit_guard_log.json`。
- `rules.UNCONFIRMED`：点过 Submit 但没看到确认 → 「未提交」，`resubmit_safe=False`，永不自动重试。
- `workday.py`：每次点页脚按钮前用 `on_review()` 重新判断是否已在 Review（进度条当前步、`h2` 为 Review、或按钮文字为 Submit）；是则交给 `_submit_review()`（门禁 → guard → 等确认 URL `/jobTasks/completed/application` 或确认文案，默认 45 秒）。重试循环不再可能直接点 Submit（Dow Jones 事故路径）。
- `runner.py`：通用翻页器的 Submit 也走 guard；非最终页上唯一按钮是 Submit 时不点；Workday 崩溃时若已点过记 UNCONFIRMED。
- 测试：`tests/unit/test_submit_guard.py`（guard 单测 + Workday mock：Review 仍显示 Self Identify 时不经门禁绝不点；门禁通过只点一次；无确认 → UNCONFIRMED 且同一岗位目录再跑被锁拦下）。mock 增加 `stale=1`、`noconfirm=1`。
- Playwright Chromium 现已在 `~/.cache/ms-playwright/chromium-1254`，单元测试全部能跑（KNOWN_ISSUES #9 已不复现）。

<!-- HISTORY: previous-operator record, not live configuration. -->
# Workday 填表经验

对象：`*.myworkdayjobs.com` / `*.myworkdaysite.com`。实现在 `src/apply/workday.py`。密码不得写入日志。

## 流程

职位页点击 Apply（已登录且有草稿时按钮可能是 Continue Application）→ 如有 Apply Manually 再点一次 → 创建账号或登录 → 多步向导（My Information / Experience / … / Self Identify / Review）→ 只在 Review 页、门禁通过后点一次 Submit。

创建账号与登录页必须在进度条出现之前识别（不要把账号页当成向导）。邮箱用 Andrew 邮箱；共用密码只从 config `secrets.workday_password_file` 指向的文件读取（或环境变量 `WORKDAY_PASSWORD`），永远不要打印密码。账号建好后立刻记入 `tracking/公司账号.xlsx`。邮箱验证用只读 Gmail。已有账号则登录并恢复草稿。若页面提示 already applied，停止，不重交。

蜜罐字段（beecatcher）不填。工作经历区块可能叫 "Work History" / "Relevant Experience"；教育可能叫 "Academic Experience"。日期输入常被展示层挡住，要点到真实输入框。第三方面板（Take Assessment、WOTC 税收抵免问卷）一律待决定，可能问 SSN / 出生日期，不自动完成。

瞬态错误页（Something went wrong / Error Code: VPS）可以刷新恢复，不算提交。

## 怎样才算已提交

同时满足：已经点过 Submit；页面出现 "Application Submitted" / "successfully been submitted" / "you have no more tasks" 一类文案；或 URL 含 `/jobTasks/completed/application`（Candidate Home，常见还有 Date Submitted）。确认后再截图。没有确认就记未提交，不加锁后的自动重试。

本轮证据：

- Dow Jones（Job_Req_55892）：最终 URL `.../jobTasks/completed/application`，确认页 "Application Submitted … You have no more tasks."，邮件 2026-11-12 12:02 ET（America/New_York，下同）。
- NVIDIA（JR2029119）：同样的 completed/application URL，确认 "Application Submitted"，邮件 00:25 ET。
- HP IQ（UNI4803）：同样 URL，确认 "Your application has successfully been submitted."，14:20 ET，有确认邮件。

## How Did You Hear About Us

这是层级 prompt（先选分组再选叶子），选项因租户而异。

- 合理来源即可：LinkedIn、Indeed、Job Board、Other、"Job Board - Other" 等。
- **禁止**选 51 Job / 51job China、104 Job Bank、Bosszhipin、MOKA、Liepin 等明显不是来源的站点。
- 若 "Job Board" 只是分组、下面没有 Other：不要选分组里的第一个叶子。NVIDIA 正式代码的 Workday 填充器在没有 Other 时选了第一个叶子 **51 Job**，已随 JR2029119 提交，无法修改。当时 run 脚本的覆盖只打在了通用 `FormFiller` 上，没有打到 `WorkdayFiller`。HP 的列表里有 "Job Board - Other" 和 "Linkedin Job post"，试跑选了 "Job Board - Other"。Dow Jones 选了 Indeed。

## 分页字段 ID 会重复

向导每一步的控件 `data-wd-key` 经常从 `wd0` 重新编号。如果门禁按 key 只保留「最后一次填写」，前一页的失败会被后一页的同号字段盖掉。NVIDIA 的 source 在第 1 步实际上没填成功（chips 为空），门禁没看到这次失败，最后却提交成了 51 Job。提交前核对必须按「步骤 + 标签」保留每一页的答案，不能只看最后一页。

## Review 重试误点 Submit

`run_workday` 在非 Review 步骤里，如果 "Save and Continue" 后步骤名没变，会最多再点 3 次同一页脚按钮 `button[data-automation-id="pageFooterNextButton"]`。这个选择器在 Review 页指向的就是 Submit。若页面其实已经到了 Review，而代码仍认为停在上一页（例如 Self Identify），第 3 次点击会直接提交，**绕过** `confirm_submit`。

Dow Jones 2026-11-12 12:02 ET 的正式提交就是这样发生的。当天 11:59 ET 的干跑里，同一套答案已通过门禁（0 个阻断）。`src` 尚未修复；Dow Jones / HP 的试跑脚本后来给页脚按钮加了拦截：不在 Review、或门禁未放行时，拒绝点击文案为 Submit 的页脚按钮。

修复要求：每次点击页脚按钮前重新判断是否已在 Review（步骤标题或按钮文案为 Submit）；若是，必须走唯一的提交通道（门禁通过、按钮只匹配到一个、该岗位尚未点过 Submit），再等待确认 URL / 文案。

## 退伍军人选项（HP）

HP 题为 "Are you a protected U.S. Military Veteran?"，选项包括：

- I IDENTIFY AS ONE OR MORE OF THE CLASSIFICATIONS OF PROTECTED VETERANS LISTED ABOVE
- I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN
- I AM NOT A VETERAN
- I DO NOT WISH TO SELF-IDENTIFY

正确项是 **I AM NOT A VETERAN**。宽松匹配（例如碰到 "VETERAN" 或 "I AM NOT" 前缀不够锚）会误选第二条。HP 干跑 run10 就选成了 "I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN"；提交前在 run 脚本里改成精确正则 `^i am not a (protected )?veteran$`，Review 读回为 I AM NOT A VETERAN 后才提交。`src` 尚未改。

## 空白工作经历条导致崩溃（HP）

向导会给工作经历点 Add，直到有 3 条（PwC / SDIC / HCII）。HP 上出现过第 4 条空白面板。run 脚本试图删掉空白条；清理后如果标题不是恰好这三段（例如多出一个空字符串），会抛 `RuntimeError("work entries not exactly PwC/SDIC/HCII after cleanup: ... ''")`，整次运行崩溃。HP 干跑 run11 和正式 run13 都因此失败（America/New_York 约 14:11、14:16）。提交前的 run14 处理成功。`src` 尚未做空白条清理。

## 其他已观察到的行为

- 国家/电话区号读回可能是 "United States of America" 这类全称，与填写值不完全一致，需要允许这种读回。
- 专业下拉往往没有 Machine Learning：HP、Dow Jones 都选了 Statistics。
- 导出管制后续题的国家列表可能不含 Guinea-Bissau（HP 只选了 China）。
- 同一公司多个申请：NVIDIA Candidate Home 在提交 AI Ops 后显示 Active 1 / Inactive 1，此前的 AI Systems SWE（追踪表第 21 行，不同岗位）变为 Inactive。

## 2026-11-14 自主性修复（`f23a3f8`、`debb2a7`、`b5dde73`）

- **名字**：Workday 会有两组都叫 "First Name" 的栏位。`_READ_JS` 记录字段所在分组标题；分组是 Preferred Name，或 input id/name 含 "prefer" → 填 Ryan；其余 First Name 填 LinFeng，Last Name 填 Zhou。勾选 "I have a preferred name" 后再填。不写 "LinFeng (Ryan) Zhou"。
- **chip 去重**：多选 prompt 的已选项同时出现在 selectedItem 和 li 里，读取时只取一次。电话区号读回 "United States of America (+1)" 与 "United States (+1)" 视为同一值，不重复加 chip。
- **弹层**：打开的 menuItem / popup 会拦截下一次点击（Salesforce Field of Study）。`dismiss_popups` 在每次填写后与点击被拦截时关闭弹层再重试。
- **Create Account 没反应**：点完后等待页面状态变化；没变化就换点击方式再试（最多 2 次），仍不行则把账号记为未确认并尝试 Sign In 一次。
- **晚翻页**：Next 之后页面晚到时，之前记录的失败填充标 `stale`，门禁不计；新快照标题变了就算已翻页，不再点 Next。
- **卡住兜底**：重试用完仍有必填空 / 报错 → `stuck_fallback.propose`（deepseek-flash，每步 1 次、每岗位 3 次），只改阻塞字段，经规则与门禁，不点按钮；失败时截图 `stuck-stepN.png`。
- **排查**：`python -m apply.wd_peek` 只读查看当前步骤；`python -m apply.job_runner` 默认干跑，已有 `submit.attempted` 或追踪表重复则拒绝运行。详见 `docs/RUNBOOK_STUCK_JOB.md`。

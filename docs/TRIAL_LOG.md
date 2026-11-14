# 试跑记录

时间一律为 America/New_York。追踪表状态列写 `Applied` 表示已提交。只根据当时的 `result.json`、确认截图/邮件、`TEST_SUMMARY_2026-11-10.md`、`ACCEPTANCE_BATCH2-3.md` 和电脑上正在用的 `tech投递2027.xlsx` 记录，不编造未找到的细节。

## 批次 1–3 与 11-10 Workday（2026-11-09 至 11-10）

独立岗位共试了 29 个，成功提交 20 个（自动 17，Ryan 协助 3），未提交 9 个。干跑未点 Submit 的不计入上述总数。

平台粗览（见 `docs/ACCEPTANCE_BATCH2-3.md` 与 `/workspace/realtest/TEST_SUMMARY_2026-11-10.md`）：

| 平台 | 结果 |
|---|---|
| Greenhouse | 可无人值守。提交：Sigma、Figma SWE、Figma DE、Scale AI、MongoDB、Point72、Garda；Nex 在 Ryan 手选 Discipline 后提交。Affirm SWE Intern 因「得知来源」未确认，本系列未交（追踪表第 31 行已有 2026-10-30 的申请，状态 rej）。 |
| Ashby | 可用。提交：Gecko AI/ML、Notion SWE、Amplify、Mercor、DriveWealth、Patreon；Rivian DE 由 Ryan 在 host 模式回答出口管制后提交。Ramp（毕业年份下拉没有 2028 等）和 Armadin（必传成绩单）未交，Ryan 后来跳过/决定不投。 |
| Workday | 11-09 搭好流程后，11-10 提交：Arrowstreet Capital（第 72 行，00:32 ET）、KLA（第 73 行，11:18 ET）、L.L.Bean（第 74 行，13:08 ET，Ryan 授权点击 WOTC 电子签）。UiPath（Ashby，第 75 行，13:35 ET）在 AI 会议记录同意规则定为 opt in 后提交。 |
| Lever | 不可用。Simbe / Tinder / FUTO 在 Submit 后遇到验证码；Zoox 即使 Ryan 亲手点提交也出现 "error verifying your application"。之后抓取和 P1 都排除 Lever。 |
| SmartRecruiters | Wellmark 由 Ryan 只答了「是否使用 AI」后提交（第 58 行）。CapTech 未到达终页（调试截图是 CloudFront 403，不是可见验证码）。LinkedIn 岗位已关闭。 |

这 20 份已提交写在追踪表第 56–75 行。过程中修过：出口管制与禁运国家、年满 18 岁、Academic Experience 被误判为工作经历、Workday 账号/登录/Continue Application、日期 overlay、WOTC 待决定、Greenhouse 来源回退等。这些已在当时的 `src` 里。Lever 学校 combobox 未修（平台已排除）。

## 端到端试跑（P2：2026-11-11 晚；P1：11-11 夜至 11-12 下午）

P2 只筛选、不打开申请表、不写 Excel。新鲜抓取 6667 行，预过滤后 1405，拉取 JD 197（失败 3），合格 121。追踪表快照当时到第 75 行（最后一行 UiPath）。选出前 15，人工读 JD 后从排名中去掉 Addepar（两份，点名排除 F-1/OPT）、CVS Health（两份，点名排除 CPT/OPT/F-1）、Vital Lyfe（春季且 100% 托兰斯现场，被误判远程）、DriveWealth PM Intern。

P1 使用各方向母版简历（不改代码，按岗跑 `run_*.py`）。结果：15 个目标里 **12 已提交**（追踪表第 76–87 行），**1 未提交且不可再自动提交**（Rilla），**2 本次不交**（纽约时报 Interactive News、HP QA UNI4802）。

### 已提交（12）

| 行 | 公司 | 岗位 | 平台 | 提交时间 | 备注 / 已知问题 |
|---|---|---|---|---|---|
| 76 | ID.me | Summer Intern 2027 - Analytics Engineer Intern | Greenhouse | 11-11 23:57 | 通勤题误选「现在住在 Mountain View/McLean 通勤范围内」。有确认邮件。 |
| 77 | Enova | Analytics Internship Summer 2027 (Hybrid) | Greenhouse | 11-12 00:12 | 「夏天是否在芝加哥」误答 No；专业 Statistics & Decision Theory。有确认邮件。 |
| 78 | NVIDIA | AI Operations Intern, AI Clouds - Summer 2027 | Workday | 11-12 00:25 | How Did You Hear 误选 51 Job；此前另一份 NVIDIA 申请在 Candidate Home 显示 Inactive。有确认邮件。 |
| 79 | Genius AI | Engineering Intern (Summer 2027) | Ashby | 11-12 00:29 | 该公司第二份（第 30 行是 Winter SWE）。有确认邮件。 |
| 80 | Bedrock Robotics | 2027 Internship Safety Engineer, Agentic Safety Case Assessment | Ashby | 11-12 00:58 | 通勤题按 Yes 提交（能够到岗）；短文对 NVIDIA 经历表述偏宽。有确认邮件。 |
| 81 | Affirm | IT Engineer Intern (Early Careers Summer 2027) | Greenhouse | 11-12 01:02 | 得知来源 Other；Current Company 填了 PwC（过往实习）。该公司第二份（第 31 行 SWE，rej）。 |
| 82 | Clay | Software Engineering Intern | Ashby | 11-12 01:22 | 学期只选了 Summer May–August。有确认邮件。 |
| 83 | Dow Jones | Summer 2027 Internship Program – Software Engineering Intern | Workday | 11-12 12:02 | 2029 简历，毕业 2029-06、Sophomore；专业 Statistics；得知来源 Indeed；竞业/董事投资 No。提交走了重试循环，绕过了门禁（答案与 11:59 干跑一致）。有确认邮件。 |
| 84 | Notion | Software Engineering Intern, iOS (Summer 2027) | Ashby | 11-12 12:40 | Swift 自评 8；该公司第二份（第 60 行 SWE Intern）。有确认文案。 |
| 85 | Gecko Robotics | Full Stack Software Engineering Intern | Ashby | 11-12 13:02 | 该公司第二份（第 56 行 AI/ML Intern）。有确认邮件。 |
| 86 | HP Inc. | Software Engineering Intern, Product & Developer Productivity - HP IQ（UNI4803） | Workday | 11-12 14:20 | 新账号；退伍军人题提交前改为 I AM NOT A VETERAN；档期 Full-time OR Part-time，全职兴趣 Yes；专业 Statistics。确认页和邮件都到了。 |
| 87 | Formulary Financial | Software Engineering Intern | Ashby | 11-12 14:34 | 11-11 23:48 自动点 Submit 后遇到 reCAPTCHA，已停止。次日 Ryan 过验证码并提交（先重传简历）。2029 简历。确认页和邮件都到了。 |

### 未提交 / 本次不交（3）

- **Rilla** Software Engineering Intern, 2028 Grads（Ashby）：12:59 ET 已点 Submit，无确认页、无邮件。未提交，不可再自动提交。
- **纽约时报** Interactive News Engineering Intern（Greenhouse）：只填不交。求职信须本人撰写、基本资质（含新闻采编）是否满足、竞业协议三项待决定。Ryan 后来决定这次不交。Greenhouse 不保存未提交草稿。
- **HP** Software Quality Assurance Intern（UNI4802）：在前 15 里，这次试跑跳过，未打开提交。

公司账号表在本轮写入了 HP 和 Dow Jones（说明为第 21–22 行）。Dow Jones 正式提交的 `result.json` 记录的是已有账号登录并恢复当天更早的草稿，不是在 12:02 那一次新建账号。


## 试跑 2（2026-11-14）

P2 全程脚本、0 次 LLM：7 天窗口排出 33 个候选（`/workspace/realtest/e2e-2026-11-14/`）。P1 目标 15 个，Ryan 01:46 ET 批准。后端 `deepseek-flash`。

**结果：15/15 已提交。** 自己完成 9 个，接手后完成 6 个（#3 SharkNinja、#4 Parspec 的规则修复重跑；#10 SWIB 的 CIS 专业规则；#1 Vanderlande 的步骤切换等待；#13/#16 Salesforce 等 Ryan 决定读研意向 = No）。无未提交、无 UNCONFIRMED。

| # | 公司 | 岗位 | 平台 | 提交时间 (ET) | 备注 |
|---|---|---|---|---|---|
| 1 | Vanderlande | Supply Chain Data & Analytics Intern | Workday | 03:41 | 接手后完成。确认 Application Submitted。 |
| 2 | Niural | AI Product Operator Intern | Ashby | 01:51 | 自己完成。薪资按岗位页最低 $20–$25 以外曾误填 $30，已另记。 |
| 3 | SharkNinja | Summer 2027: Data Science Intern (May to August) | Greenhouse | 01:59 | 残疾题曾被当成专业题，修复后重跑提交。 |
| 4 | Parspec | Applied AI Engineer Intern | Ashby | 02:03 | 字段重挂导致门禁误拦，修复后重跑提交。 |
| 5 | Nooks | Software Engineer, Intern | Ashby | 02:01 | 自己完成。 |
| 6 | Vital Lyfe | Software Engineering Internship - Summer 2027 | Ashby | 02:05 | 自己完成。工作授权措辞需留意。 |
| 9 | The New York Times | ML Scientist Intern | Greenhouse | 02:06 | 自己完成。 |
| 10 | State of Wisconsin Investment Board | Data Analytics Engineering Intern | Workday | 02:47 | 接手：租户无 ML/Statistics，认可 Computer and Information Science。确认 completed-application URL。 |
| 13 | Salesforce | Summer 2027 Intern - AI Research Incubator | Workday | 13:13 | Ryan 定读研意向 No；地点 1/2/3 分别为 SF/Palo Alto、Chicago/Naperville、New York City。SubmitGuard 点一次。确认 Application Submitted（completed-application URL）。 |
| 14 | The New York Times | Data Analyst Intern | Greenhouse | 02:07 | 自己完成。 |
| 15 | Samsung | ePro AI Business & Data Analyst Intern | Workday | 03:38 | 自己完成。标题原有双空格，归档和待写入 tracker 已改成单空格。确认 Application Submitted。 |
| 16 | Salesforce | Summer 2027 Intern - Applied AI Strategy & Research | Workday | 13:18 | 与 #13 相同：读研意向 No，地点互不相同，签证 F-1 (CPT)。SubmitGuard 点一次。确认弹窗 Application Submitted + completed-application URL。 |
| 18 | Nexus Cognitive Technologies | Data Engineering Intern | Ashby | 02:09 | 自己完成。 |
| 20 | Horizon3.ai | Research Intern, Adversarial Intelligence | Ashby | 02:09 | 自己完成。 |
| 21 | REGENT | Embedded Software Engineering Intern (Summer) | Ashby | 02:10 | 自己完成。 |

指标（含所有尝试）：99 次 LLM，约 136 万 input / 121 万 cached / 14.4 万 output tokens，约 $0.113。汇总在 `e2e-2026-11-14/p1/summary.json`。

Excel：15 行 tracker 与 4 个 Workday 账号（Vanderlande、SWIB、Salesforce、Samsung）已整理在 `p1/batch_tracker_rows.json` 与 `batch_account_rows.json`，**尚未写入** 电脑上的 `tech投递2027.xlsx` / `公司账号.xlsx`（2026-11-14 13:21 ET 电脑离线）。代码与文档（`cfae724` 之后）同样待同步。

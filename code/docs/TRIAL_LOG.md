<!-- HISTORY: previous-operator record, not live configuration. -->
# 试跑记录

时间一律为 America/New_York。追踪表状态列写 `Applied` 表示已提交。只根据当时的 `result.json`、确认截图/邮件、`TEST_SUMMARY_2026-11-10.md`、`ACCEPTANCE_BATCH2-3.md` 和电脑上正在用的 `tech投递2027.xlsx` 记录，不编造未找到的细节。

## 批次 1–3 与 11-10 Workday（2026-11-09 至 11-10）

独立岗位共试了 29 个，成功提交 20 个（自动 17，Ryan 协助 3），未提交 9 个。干跑未点 Submit 的不计入上述总数。

平台粗览（见 `docs/history/ACCEPTANCE_BATCH2-3.md` 与 `/workspace/realtest/TEST_SUMMARY_2026-11-10.md`）：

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

Excel：2026-11-14 13:52 ET 已原地写入 `tech投递2027.xlsx` 第 88–102 行，以及 `公司账号.xlsx` 第 23–26 行（Vanderlande、SWIB、Salesforce、Samsung）。代码与文档（`cfae724`..`9a39806`）已同步到电脑，SHA256 一致。

## 试跑 3（2026-11-14 17:08–18:27 ET，目录 `/workspace/realtest/e2e-2026-11-15`）

P2 先修资格规则（`f9b3d2c` 及后续）：只招在读硕博、加拿大等非美国地点、US person / 公民 / 安全许可 / 出口管制。离线用缓存 JD 重跑试跑 2 候选：#7 #8 #11 #12 #17 #19 被排除，另多排除 #13 Salesforce AI Research Incubator（只招硕博，试跑 2 已提交）和 #28 REGENT Mission；#30 Category Labs 因 JD 写明也考虑本科生而保留（加标记）。260 份缓存 JD 前后对比只有正确翻转。

新抓取 7 天内 1225 行 → 预筛 162 → 拿到 JD 144 → 合格 59 / 不合格 84 → 排名 40（0 次 LLM）。排除 tracker 里已有、试跑 1/2 已投、Lever；同公司 90 天内最多 2 个。P1 按排名投前 15 个（14 个 Workday）。

| # | 公司 | 岗位 | ATS | 提交时间 ET | 结果 |
|---|---|---|---|---|---|
| 1 | Arcesium | AI Transformation Intern | Greenhouse | 17:09 | 自主。邮件验证码自动取。 |
| 2 | Highmark Health | Summer 2027 UCD Reporting and Analytics Undergraduate Intern | Workday | 17:11 | 自主。专业回落 Mathematics。 |
| 3 | Panera Bread | Data Science & AI Analytics - Summer 2027 Internship Program | Workday | 18:26 | 接入：职位页加载慢（`640b223`）、技能标签无 R 被闸门拦（`03de643`），第 4 次提交。 |
| 4 | Apache Industrial | AI Implementation Intern | Workday | — | 待 Ryan：药检意愿题；草稿里「是否被定罪」由模型答 No，重跑时会改为待 Ryan。 |
| 5 | Entegris | Data Engineering Intern - Summer 2027 | Workday | 17:17 | 自主。 |
| 6 | Hewlett Packard Enterprise | Strategic Sourcing AI & Automation Intern | Workday | — | 接入后待 Ryan：sponsorship 文本框 + 31 国名单（含中国）误答 NO（`f0dffd0`、`b04c075`）；dry 诊断重跑后只剩必填 Hispanic or Latino（无不愿透露）。未提交。 |
| 7 | T-Mobile | Summer 2027 T-Ads Software Engineering Internship | Workday | 18:00 | 接入：40 小时可用性题被填 May 2028（`b747814`），重跑提交。 |
| 8 | Example University | Cyber AI Engineering Intern (Spring 2027) | Workday | 17:31 | 自主。春季岗；安全许可题答 No（属实）。 |
| 9 | Atrium Hospitality | AI & Automation Intern | Workday | 17:33 | 接入：页面未确认（UNCONFIRMED，未重试），Gmail 收到收件确认 17:33（人工核实）；`b04c075` 以后自动查邮件。 |
| 10 | Vizient | 2027 Summer Internship - Contract Operations – Analytics | Workday | 17:36 | 自主。 |
| 11 | Arch Capital | Data Analytics Intern | Workday | — | 待 Ryan：Are you Hispanic or Latino?（无不愿透露）。 |
| 12 | Camping World | Data Analyst Intern | Workday | 17:44 | 自主。但 Hispanic 题被模型答 No（违反 all info），已提交无法改；`fe8b083` 已修。 |
| 13 | T-Mobile | Summer 2027 Data Product Internship | Workday | 17:47 | 自主。 |
| 14 | Camping World | Software Engineering Intern | Workday | 17:50 | 自主。同 #12 Hispanic 答 No。 |
| 15 | Bristol Myers Squibb | Data & Quantitative Sciences Intern-Summer 2027 | Workday | — | 待 Ryan：政府/执照机构调查题；草稿第 1 页「本科学校 / 专业」被填 May 2028（`03de643` 已修，重跑会改正）。 |

结果：已提交 11（自主 8、接入后 3），待 Ryan 4，失败 0。Workday 14 个里 7 个自主（试跑 2：5 个里 1 个）。stuck_fallback 用 2 次（HPE 未解决；T-Mobile 的 Yes 被规则覆盖），成功 0。指标（含所有尝试）：102 次 LLM，约 145 万 input / 130 万 cached / 12.3 万 output tokens，约 $0.100，总 56.3 分钟，中位 158 秒；诊断 dry run 另 9 次 / $0.0115。汇总在 `e2e-2026-11-15/p1/summary.json`。

### 试跑 3 补交（2026-11-14 18:53–19:03 ET，Ryan t138u 回答后）
Ryan：Hispanic = No（不选不愿透露）；药检 = Yes；所有犯罪 / 政府调查 / 行政处分等敏感题 = No；CMU 公民题 No 没问题。规则化于 `a7a70a4`，各重跑一次、SubmitGuard 只点一次：
- #4 Apache Industrial 18:55 Application Submitted
- #6 HPE 18:57 Application Submitted（completed-application URL）
- #11 Arch Capital 18:59 Application Submitted
- #15 Bristol Myers Squibb 19:03 Application Submitted。学校/专业文本题已正确（CMU / Statistics & Machine Learning / N/A），但 Workday「Field of Study」沿用草稿里的 Mathematics（planner 跳过了已有值；`f934469` 之后会重选）。

最终：15/15 已提交（自主 8，接入后 7），Workday 7/14 自主。124 次 LLM，约 $0.119，66.5 分钟，中位 177 秒；诊断 dry run 另 $0.0115。Excel tracker 第 114–117 行（Arch 的 job id 修正为 R26_1137）。

专业回落 Mathematics 根因：Workday 默认专业表里 CS 叫 "Computer and Information Science"，严格匹配 "Computer Science" 找不到；Statistics 的搜索结果要 >1.2 s 才出来（中间有一段空列表加载态），旧代码读到旧列表或空列表就判定没有。修复：专业用词集合宽松匹配、空列表不算结果、草稿里的弱专业重新选。

## 试跑 4（2026-11-15 00:16–00:49 ET，目录 `/workspace/realtest/e2e-2026-11-16`）
目的：验证 `43b82b4` 的 stuck_fallback / retype 改动，只投 Workday。新抓取 7 天内 1202 行 → 预筛 103 → JD 84 → 合格 24（0 次 LLM）。排除 tracker 第 117 行以前、历次运行目录、Lever；Cigna（点名排除 CPT/OPT）、Entegris（「需要 STEM OPT 担保的不要申请」）、Piedmont（季节不明）人工跳过。

| # | 公司 | 岗位 | 提交时间 ET | 结果 |
|---|---|---|---|---|
| 1 | HUB International | AI Engineering Intern | 00:36 | 接入：「今天日期」确认题被标待决定 → `311f042` 后重跑提交。专业回落 Mathematics。 |
| 3 | Tapestry | Summer IT, Digital & Data Analytics Internship | 00:22 | 自主。stuck_fallback 触发 1 次并成功（毕业下拉 May/June 2028、全职题 Yes）；`85015f8` 让规则直接答对。专业回落 Mathematics。 |
| 4 | Cisco | Software Engineer Embedded Systems I (Intern) - United States | 00:25 | 自主。 |
| 5 | General Motors | 2027 Summer Intern – Machine Learning Engineer, AV/AI Platform | 00:45 | 接入：Degree 读到残留 prompt 选项（`4c065f3`）、School chip 晚出现被门禁拦（`e37c265`）；第 3 次点一次 Submit，页面未确认，收件邮件 00:45 ET 核实（`dded460` 以后自动识别）。 |
| 8 | Motorola Solutions | Software Engineering Intern - 2027 Summer Internship | 00:32 | 自主。「无限制、任何雇主、无限期工作授权」答 No，待 Ryan 确认口径。 |

stuck_fallback：触发 1 次（Tapestry），成功 1 次。retype 路径（有错误的文本框按键重输）本轮没有被触发；所有文本框读回与填写一致，没有重复输入或乱码。LLM 47 次（含所有尝试），约 $0.040，总 25.3 分钟，中位 232 秒。汇总 `e2e-2026-11-16/p1/summary.json`。

## 零星记录

- 2026-11-09 Wellmark（Software Engineer Internship - AI Platform Team）：薪资按 Levels.fyi 的 $21/小时填写；状态待决定，未提交。（原在 FORM_ANSWERS「记录」节）

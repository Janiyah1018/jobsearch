# 表单标准答案（FORM_ANSWERS）

投递 agent 每次填表前必读。个人事实以 `reference doc/all info.txt` 和 `memory/WORKFLOW_PREFERENCES.md` 为准；不编造，答不了的必填项留空并标记「待决定」。

## 资格判断
- 只要 JD 没有明确要求 Master 或 PhD 学生，就可以投。
- 不管 early program / junior / senior 的措辞，也不管 CPT、sponsorship 的说明。

## 标准答案
- 期望薪资：JD 或岗位页写了就填写的数（区间取最低值，见 all info.txt）；没写且必填时，查 Levels.fyi / Glassdoor 上该公司同类实习的中位数；查不到时 SWE/AI 填 $30/小时，Data 填 $25/小时。按表单单位换算（年薪 = 时薪 x 2080，月薪 = 时薪 x 173.3），并在日志里记下来源。
- 驾照：没有。
- 从哪里得知职位：Job board；没有 Job board 选项时选 Other。若 Job Board 是分组、下面只有具名招聘网站、没有 Other：不要选分组里的第一个（2026-11-12 NVIDIA 已误选 51 Job，一个中国招聘网站，提交后无法修改）。优先选 LinkedIn Jobs 或 Indeed；不要选 51 Job、104 Job Bank、Bosszhipin、MOKA 等明显不是来源的网站。Ryan 实际是通过 Simplify / GitHub internship feeds 找到岗位的，这些通常不在列表里。Workday 分页时同一 field ID 会在后续页被覆盖，提交前核对应保留每一页的来源答案，不能只留最后一页。
- 美国工作授权（2026-11-15 Ryan 定）：所有「是否有权在美国工作」类问题一律答 Yes / 选「I am authorized ...」，包括「unrestricted employment authorization ... any employer ... unlimited duration」这种问法（Motorola 2026-11-15 被模型答成 No）。Sponsorship / 签证 / 公民身份 / CPT 是否已批准等问题不归这条，照旧如实回答。
- Pronouns：He/Him。
- 名字（2026-11-14 Ryan 定）：法定名 First Name = LinFeng，Last Name = Zhou，全名 / Legal Name / 签名 = LinFeng Zhou；首选名（Preferred First Name / Preferred Name / Workday「Preferred Name」分组下的 First Name）= **Ryan**，Preferred Last Name = Zhou。「I have a preferred name」勾选。任何名字栏都不要写「LinFeng (Ryan) Zhou」。
- 办公地点 / 可去哪些城市：多选题一律全选（勾选所有列出的地点，None / Other 除外）。只能单选或要排序时：优先 JD 本身写的工作地点，其次 Bay Area（San Francisco / SF Bay Area / San Jose / Palo Alto 等）> Chicago > New York > Pittsburgh > Los Angeles，选列表里排名最高的；有 Either / Any / 都可以 这类选项时直接选它。
- 短信 / WhatsApp / text message 通知同意：一律 Yes（勾选同意），不由模型临时决定。
- 「是否愿意被考虑其他职位 / consider me for other roles」：Yes。
- 毕业年份 / 教育 End Date 年份下拉里没有与当次简历一致的毕业年份：留空，标记待决定（原因 "no 2028 graduation year option" 或 "no 2029 graduation year option"）。例：用 2028 版简历时，Ashby 教育区块的年份下拉只到 2027（2027–1908）。
- 最早入职 / earliest start date：暑期实习填 all info 里的 Summer 2027 availability 开始日（May 1, 2027），不用 remote 的 Nov 2026；只有 JD 明确是 fall / off-cycle / co-op / 立即入职时才不套用。
- 专业没有完全对应的选项时：优先选 Machine Learning（或最接近的 ML 选项）；若选项里没有 ML，则按 Statistics、Computer Science、Mathematics 的顺序选（例如 Enova 的 "Statistics & Decision Theory"）。不要在没有 ML 选项时仍强制填 Machine Learning，否则必填项会空着。Workday 里 CS 常叫 "Computer and Information Science" / "Computer Science and Engineering"，算 CS，排在 Mathematics 前面；草稿里存着更差的专业（如 Mathematics）时换成更好的。
- 吸烟：不吸烟。
- 利益冲突 / 与员工的关系：均不适用。
- 竞业 / 不招揽 / NDA / 保密协议：问是否受这类协议约束（non-compete、non-solicit、NDA、confidentiality agreement、restrictive covenant）一律 No。问是否**愿意签署** NDA 的是同意题，不在此列。
- 退伍军人自愿自我认同：只选精确的 I AM NOT A VETERAN（或 No, I am not a veteran）；不要选 I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN。没有这一项时，必填记待决定。
- 下拉 / 搜索框里没有符合事实或本文件规则的选项时：不要退而选「最接近」的、第一个或唯一一个搜索结果；必填记待决定，选填留空。专业、得知来源按各自的回退顺序处理。
- 是否曾在该公司工作：否（除非 all info.txt 另有记录）。
- 预计毕业：与当次上传的简历模板一致。2028 版简历（默认，以及所有非 SWE 方向）填 2028 年 5 月；P2 选用 2029 版 SWE 简历（`SWE\Ryan Zhou Resume.pdf`，面向允许 sophomore / class of 2029 的岗位）时，表单填 2029 年 6 月，跟简历一致。据此填写毕业日期、预计毕业年月、Class of / class year，以及由毕业时间推导的年级 / academic standing（2028 为 Junior，2029 为 Sophomore）。若问的是毕业后全职到岗时间，也按该毕业年月填。暑期实习的最早入职日期仍按上面的 Summer 2027 availability（May 1, 2027），不改成毕业时间。
- SSN：永不填写，必填时标记待决定。
- WOTC / Work Opportunity Tax Credit / 税收抵免资格问卷（SNAP / food stamps、TANF / welfare、退伍军人、残疾、重罪、失业 / 领取失业金等资格题）：一律答 No。这类问卷上的 SSN 和出生日期永不填写，标记待决定。若还有其他未被上述「一律 No」覆盖的必答题，也留空并标记待决定，不要编造。这与申请表里自愿自我认同（veteran / disability self-ID，通常有「不愿作答」选项）不是同一套题。
- 「是否使用 AI 填写本表」：agent 不作答，留空，其余填完后标记待决定，由 Ryan 本人作答。
- AI 会议记录 / notetaker / 面试录音同意，以及对雇主使用 AI 处理申请或个人数据的同意：选择同意 / opt in（自动填写，不再放 pending，不要 opt out）。
- 雇主在招聘中使用 AI 匹配 / 筛选候选人、并询问是否 opt out 的题目：不要 opt out，选择允许 AI 匹配的选项（自动填写，不再放 pending）。
- 「是否有资格获得基于美国 STEM 学位的 24 个月 OPT 延期」（Are you eligible for a 24-month OPT extension based upon a US degree in STEM? 及同类问法）：Yes。这与「你目前是否在 OPT 期内」不是同一题，后者仍按事实填写。
- 通勤 / 居住 / 搬迁 / 到岗（2026-11-12 起，取代此前「只有 Pittsburgh 才答 Yes」的口径）：是否现在住在通勤范围内 / currently live within commuting distance / already in the area / 能否通勤 / 每周 N 天到办公室 / 是否愿意搬迁 / 是否能现场办公：对**任何**工作城市一律答 Yes。（例外：问是否需要搬迁补贴 / relocation assistance 的题不在此列，按事实或待决定。）
- 是否**将在实习期间**在当地 / will you be local to [city] for the summer / willing to relocate / available to work in [city]：答 Yes。2026-11-12 Enova「Will you be local to Chicago for the summer of 2027?」曾误填 No 并已提交，后续不得再这样填。
- 问「你所在城市 / 现居哪里」这类填空或选城市的题不是 Yes/No 题，仍按 all info 填 Pittsburgh。
- 地点类下拉框必须从建议列表里选中（例如 Lever Current location：先输入再点选 Pittsburgh, PA, USA，不能只打字不选）。
- 偏好工作地点 1/2/3（多个下拉、要求排序，如 Salesforce Preferred Location 1/2/3）：选互不相同的地点，按「JD 地点优先，然后 Bay Area > Chicago > New York > Pittsburgh > Los Angeles」，再用不在该名单里的其余选项补齐；选项不够就不填后面的（Location 1 仍必填）。不要三个都填同一个城市。
- 实习结束后是否打算攻读研究生 / enroll in a postgraduate degree following completion of this internship（2026-11-14 Ryan 定）：一律答 No。这与预计毕业日期不是同一题（毕业日期仍按简历模板填）。
- Current company / Current employer / 当前公司（2026-11-14 Ryan 定）：填实验室名 **Augmented Design Capability Studio**（CMU HCII 的 lab，不写 Carnegie Mellon University）；问当前职位 / current title 填 **Research Assistant**。PwC、SDIC 都是过往实习，不是当前雇主。绝不填 Lucina / Lucina - Personal AI Agent（个人项目）。
- 经历/雇主类字段一般只填这三段：PricewaterhouseCoopers (PwC)（IT Consulting Intern）；SDIC Securities（Assistant to Chief Analyst, Chemical Industry Research）；Carnegie Mellon University HCII / Human-Computer Interaction Institute — Augmented Design Capability Studio（Research Assistant）。不要填 Lucina、Fumount 等个人项目作雇主。
- GitHub 链接：https://github.com/RyanZhou123232
- 要求上传成绩单（transcript）：不上传任何文件；必填时其余照常填完，标记待决定（原因 "transcript required"），由 Ryan 自己上传；选填就留空。
- 经历里 CMU HCII（Augmented Design Capability Studio）这一条是在职：勾「I currently work here / 目前在职」，结束日期留空（2026-11-14）。PwC、SDIC 不勾，填结束日期。
- 可重复添加的经历区块（Add another / Add Work Experience）：依次填 PwC、SDIC Securities、CMU HCII 三段，不够就点 Add 补齐；教育只填 CMU 一段；网站、语言等其他区块不额外添加。

- 问是否年满 18 岁（18 years of age or older）：Yes（依据：出生于 2006 年，见上方 export control 答案）。
- 出口管制（export control）问国籍 / 永久居留国家：填 "China, citizen since birth (2006); Guinea-Bissau, permanent resident since 2018"（下拉 / 选项式：国籍选 China，永久居留选 Guinea-Bissau）。问是否为禁运国家（North Korea / Syria / Iran / Cuba 等）公民、国民或居民：No。自动填写，不再放 pending。
- 雇主 / ATS 注册账号（Workday 每家公司一个、iCIMS、Taleo 等）：邮箱用 Andrew 邮箱；密码默认用 Ryan 的共用密码（环境变量 WORKDAY_PASSWORD）。网站嫌复杂度不够时，用网站自己推荐的强密码；没有推荐就按网站列出的规则生成一个强密码。账号建好后立刻把实际使用的密码记进 tracking\公司账号.xlsx。日志和报告里不出现密码。

## 提交前
- 每个字段填完都要读回核对。不做提交前截图；只在提交成功后截确认页，存档并写进 Excel。
- 还有待决定事项，或者没有 Ryan 的同意（在开启自动提交之前），一律不提交。

## Excel 记录
- 更新 `tracking\tech投递2027.xlsx` 和 `tracking\公司账号.xlsx` 时，必须在 Ryan 的电脑上直接改正在用的那两个文件（用本仓库的 `apply.tracker_write` / `apply.accounts.append_account`，在电脑上对着直播路径跑）。不要把 Excel 拷到 VM 改完再传回去，也不要用一份 `.new.xlsx` 整文件覆盖。
- 不要做任何备份：不要 `.bak`、`*.backup-*.xlsx`，也不要 `tracking\backups` 文件夹。写完读回核对。
- `公司账号.xlsx` 的密码列（PW）不出现在日志、报告或终端输出里。

## 状态
- 已提交：雇主页面有明确的成功确认；截图并写入 tech投递2027.xlsx。
- 待决定（pending）：表已填好，但需要 Ryan 决定（AI 题、薪资、答不了的题、要不要提交）。
- 未提交：提交失败，或决定不投。被反爬拦截（DataDome / Cloudflare 等，状态 BLOCKED）或弹出验证码拼图（CAPTCHA）时也记未提交，写明原因；点过 Submit 之后不自动重试。

## 维护
新定下来的常见问题答案，同时更新本文件和 Grok Bot 里的「Job application form answers」skill。

## 记录
- 2026-11-09 Wellmark（Software Engineer Internship - AI Platform Team）：薪资按 Levels.fyi 的 $21/小时填写；状态为待决定，未提交。

## 敏感信息题（Ryan，2026-11-14）
- 「Are you Hispanic or Latino?」：No（不是西语裔）。不要选「不愿透露」。种族仍按 Asian。
- 愿不愿意接受药检 / controlled substance test：Yes。
- 所有犯罪记录 / 定罪 / felony / misdemeanor / 是否被起诉 / 政府或执照机构调查、行政处分 / debarment / 排除名单等敏感背景题：一律 No（WOTC 的 felony 题同样 No）。题目是反向措辞（例如 "free of convictions"）时记待决定。
- 表单问「需安全许可，是否美国公民」：如实答 No。

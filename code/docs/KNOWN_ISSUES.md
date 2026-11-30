<!-- HISTORY: previous-operator record, not live configuration. -->
# 待修问题

> 2026-11-13 更新：#1–#6、#9–#12 已在 `src` 修好，#7 部分修好，提交与测试见 git log。下面保留原始描述和证据。

（原文）代码冻结时，下列修复只存在于试跑脚本（`/workspace/realtest/e2e-2026-11-11/apply/*/run_*.py`）或只是已记录的缺陷。解冻后按条目改 `src` 并补测试。不要在没有确认页的岗位上重试 Submit。

## P1 / Workday / 填表

### 1. 专业回退顺序是 Statistics > CS > Math（已修 `d6be190`）

**现状：** `rules.MAJOR_FALLBACK` 仍是 "Machine Learning"；没有 ML 选项时 `answer_planner` 仍强制填 Machine Learning，必填项会空着或填不上。  
**应改：** 精确匹配 Statistics & Machine Learning（或同类写法）→ 有 ML 则选 ML → 否则 Statistics → Computer Science → Mathematics。  
**证据：** Enova Discipline 选了 "Statistics & Decision Theory"（2026-11-12）；HP、Dow Jones 的 Field of Study 在没有 ML 时选了 Statistics。批次 3 的 Nex 也曾因没有 ML 而停下，由 Ryan 手选同一 Statistics 项后才提交。NVIDIA / Dow Jones / HP 的 run 脚本已按此顺序覆盖，`src` 没有。

### 2. Workday「得知来源」不要选分组里的第一个叶子（已修 `6467f43`）

**现状：** `WorkdayFiller` 在没有 Other 时会选 Job Board 分组下的第一个叶子。  
**应改：** 优先 LinkedIn、Indeed、Other、Job Board - Other；禁止 51 Job / 104 / Bosszhipin / MOKA 等。覆盖必须打在 Workday 填充路径上，不只是通用 `FormFiller`。  
**证据：** NVIDIA AI Ops Intern（JR2029119，2026-11-12 00:25 ET，America/New_York）已提交为 "Job Board > 51 Job"。`result.json` 的 `post_run_notes` 写明：run 脚本的覆盖没打到 `WorkdayFiller`。

### 3. 分页字段 ID 重复导致门禁漏检（已修 `f809808`）

**现状：** Workday 每一步重新使用 `wd0`、`wd1`…… 门禁若按 key 只留最后一次填写，会丢掉前一页的失败。  
**应改：** 按「步骤 + 标签」保留每一页答案；提交前检查所有步骤的必填和失败项。  
**证据：** 同上，NVIDIA 第 1 步 How Did You Hear 的填写 `ok=False`（chips 为空），被后续步骤的 `wd0` 覆盖，门禁没拦住错误来源。

### 4. `run_workday` 重试循环可能绕过门禁直接点 Submit（已修 `19cdac7`）

**现状：** 步骤未前进时，循环继续点 `pageFooterNextButton`。该按钮在 Review 页就是 Submit。若页面已到 Review、代码仍以为停在 Self Identify，会不经 `confirm_submit` 就提交。  
**应改：** 整个程序只留一条提交通道。每次点击前重新判断是否已在 Review；是则必须门禁已通过、按钮只匹配到一个、该岗位尚未点过 Submit；点完要等确认 URL `/jobTasks/completed/application` 或确认文案。  
**证据：** Dow Jones Summer 2027 SWE Intern，2026-11-12 12:02 ET 正式提交走的是这条重试路径，不是 `run_dow_jones.py` 的门禁。11:59 ET 干跑的同一套答案已通过门禁。见该次 `result.json` 的 `incident` 字段。HP / Dow Jones 试跑脚本后来加了页脚按钮拦截，`src` 没有。

### 5. 退伍军人自我认同的匹配过宽（已修 `d6be190`）

**现状：** 规划器可能把 "I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN" 当成否。  
**应改：** 只选精确选项 `I AM NOT A VETERAN`（或同等 "I am not a veteran"）。  
**证据：** HP IQ UNI4803 干跑 run10 误选了 "IDENTIFY AS A VETERAN" 那一项；提交前在 `run_hp_v2.py` 里改成精确正则，Review 读回为 I AM NOT A VETERAN 后于 14:20 ET 提交。

### 6. 空白工作经历条会让运行崩溃（已修 `cbfbd51`）

**现状：** `setup_entries` 点 Add 后，页面可能多出一条空白工作经历。试跑脚本的清理若发现不是恰好三段，会 `RuntimeError` 并中止。  
**应改：** 删除确认空的多余条，不要因为多一个空面板而崩溃；清理失败应记待决定或可恢复错误，而不是整次崩溃。  
**证据：** HP run11（干跑）和 run13（正式，约 14:16 ET）报错 `work entries not exactly PwC/SDIC/HCII after cleanup: [..., '']`。

### 7. 项目自带门禁覆盖不了「未知题」（部分修：f809808 项目级门禁、796382d 翻页前必填扫描；未知题自动识别仍未做）

**现状：** `confirm_submit` 是可选回调；`src` 没有统一的「未知必填题必须待决定、不得提交」检查。试跑里各份 `run_*.py` 各自实现门禁。LLM 或规则对没见过的必填题作答后，项目代码仍可能提交。  
**证据：** Clay 第一次干跑把两个夏季窗口都选了，只被**该次脚本**的门禁拦住。HP 第 4 步「档期 / 是否对全职感兴趣」 initially 不在站立规则里，跑到待决定后才用 run 覆盖作答。NVIDIA 来源错误也没被项目门禁抓住（与第 3 条叠加）。参考仓库评估里建议：翻页前做必填项扫一遍，并只留一条受保护的 Submit 通道（见 `REFERENCE_PROJECTS_REVIEW.md`）。

### 8. 试跑修复都在 run 脚本里，不在 src（已过时：修复已回写 src）

上面 1–7 以及通勤三类题、竞业一律 No 等，正式代码都还没改。box 与电脑上的 `src/apply` 在试跑结束时是对齐的，都不含这些修复。

### 9. 单元测试因缺少 Playwright 自带 Chromium 而失败（已解决：.venv 与 Playwright Chromium 已重装，2026-11-13）

`.venv` 重建后，Playwright 记录的浏览器路径 `/home/box/.cache/ms-playwright/chromium-1254/chrome-linux64/chrome` 不存在。pytest 缓存里 154 条用例中有 23 条 lastfailed（均为会启动浏览器的用例），其余 131 条可视为通过。有界面的系统 Chrome（`/home/box/.apply-v2-profile`）仍可用来跑申请，不受影响。修复：安装 Playwright Chromium，或让测试使用已验证可用的 Chrome 通道。

## P2 资格判断漏筛

本轮 P2 排出了前 15，人工读 JD 后从排名中拿掉了以下岗位（它们本来会被交给 P1）。`eligibility.py` 尚未改。

### 10. 签证措辞：明确排除 F-1 / OPT / CPT 时应判不合格（已修 `5bb34e4`）

「不赞助签证」目前只打标、不是硬性淘汰（CPT 实习通常仍可投）。但 JD 若把 F-1/OPT/CPT **点名**为不接受的 sponsorship，应直接不合格。  
**证据（人工复核后移除）：**

- Addepar Data Engineering Intern 与 AI Engineering Intern：JD 写 "without requiring current or future visa sponsorship (e.g. H-1B, F-1/OPT)"。
- CVS Health 两份 Innovation & Technology Internship（Undergrad / Graduate）："sponsorship not available ... includes participation in CPT, OPT, and F-1 Visa programs"（研究生岗另外还是 Master's-only）。

### 11. 非暑期 + 现场：远程判断有误（已修 `5bb34e4`）

非暑期（春季/冬季等）且非远程、非匹兹堡的岗位应淘汰。Vital Lyfe Software Engineering Internship - Spring 2027 写明 "100% onsite in Torrance, CA (remote or hybrid work will not be considered)"，`eligibility.py` 误判为远程，进了排名（原第 14），人工复核后移除。

### 12. 产品经理等非 SWE/AI/Data 方向（已修 `5bb34e4`）

DriveWealth "AI CAP Product Manager Intern - Summer 2027" 被排到第 9，不在约定的 SWE / AI / Data 方向里，人工判断剔除。预过滤应按标题排除 PM / Product Manager 实习。该 JD 同时还有不赞助签证、不支持 work authorization 的措辞。

### 13. 试跑 2（2026-11-14）发现并已修的 P1 问题

- 期望薪资没读岗位页上公布的薪资：Niural 页面写 $20–$25/hr，答了默认 $30（已提交，无法改）。已修 `1c10067`：`runner.adopt_jd_pay()` 从岗位页读薪资，区间取最低值（all info.txt 口径）。
- 残疾自我认同题里的 "major life activities" 被当成「专业」题（SharkNinja），导致待决定。已修 `69571e4`。
- Ashby 切换 Overview/Application 标签后字段换了 key，第 1 轮的超时失败一直留在门禁里（Parspec），其实第 2 轮已全部填好。已修：同页同标签、后一轮成功的填写可以抵消前一轮换了 key 的失败（`final_gate._superseded`，一个成功只抵一个失败）。
- Workday 经历里 lab 那条现在勾「I currently work here」、不填结束日期（`rules.EXPERIENCE_ENTRIES[2].current=True`，`1c10067`）。
- Workday 字段学科没有 ML/Statistics 时，CS 选项叫「Computer and Information Science」，现在算作 CS 那一档（SWIB）。
- Workday 点 Next 后标题还没变，就把正在切换的旧步骤重新规划，填写全部超时，最终闸门拦下（SWIB 是跳过了 My Experience，Vanderlande 是两次待决定）。已修 `62c2ac5` + `f7313af`：标题变了就算前进；标题没变且没有报错时，最多再等 12 秒再重新规划。
- 「是否打算读研究生（postgraduate）」不是毕业时间题（Salesforce 曾填成 May 2028）。2026-11-14 Ryan 定为 No，已写入规则与 FORM_ANSWERS。
- Create Account 后页面状态不明、但随后收到验证邮件或能登录时，账号其实已建好；以前不记账号（Salesforce、Samsung，本次手工补记到 `account.json`）。已修 `f7313af`：之后确认时补调 `on_account_created`。
- 指标：没调 LLM 的运行费用记 0；汇总合计包含所有尝试（`767dd1c`）。

### 14. 待定：工作授权单选题选了「authorized … for any employer」（未修）

Vital Lyfe（Ashby，已提交）：「Are you legally authorized to work in the United States?」是单选，模型选了 "I am authorized to work in the United States for any employer"。按 all info.txt，一般性的「是否有美国工作授权」答 Yes，但 F-1 只能通过 CPT 为特定雇主工作，「for any employer」这一项不准确。没看到其余选项，规则尚未写；需要 Ryan 定口径后再加代码规则（例如有「需要 sponsorship / 签证」类选项时不选「any employer」）。

## 其他已知限制（不是新发现的代码缺陷）

- Ashby / Workday 的公开 JD API 不含申请表上的成绩单等字段；这类题要到 P1 才拦下来（例如更早的 Armadin）。
- Greenhouse embed 拉取 JD 偶发 `IndexError`（本轮 Databricks、Coinbase）；Wells Fargo Workday JD 返回 HTTP 406。失败的岗位不会进入申请列表。
- Lever 整平台排除，不修 Lever 填表。

## 邮件状态同步

### 15. 自闭合单元格写入会吞掉 N/O/Q（已修，本次提交）

空的 L/M 是 `<c r="L7" s="1"/>`。旧正则把自闭合的 `>` 当成开标签，`.*?</c>` 会删掉后面的简历链接和岗位 URL。2026-11-14 首次写入后已从超链接和共享字符串恢复；`excel_update._set_cells` 改为先匹配自闭合格、再按列重建行。

### 16. 复核清单（不猜，不自动写）

Ryan 最关心进入下一轮的信号（OA / Interview / Offer）。首次全量里这类只有 Netic r50 的 OA；没有面试或 Offer。

以下 4 条确认信 Ryan 已于 2026-11-14 批准，在代码提交并同步之后写入（只改 L/M）：

- r23 Duolingo：投递确认（正文有防诈骗「Unfortunately… scammers」）。→ Applied，备注 `10-30 收到确认`（旧邮箱）。
- r51 宁德时代：中文确认信，发件 CATL。→ Applied，备注 `11-02 收到确认`。
- r8 FUTU：中文确认「感谢你投递富途…」。状态已是 Applied，只追加 `10-27 收到确认`。
- r49 Greystar：「Application Was Received」，规则与模型曾不一致。→ Applied，备注 `10-31 收到确认`。

其余仍未写、留待以后看的包括：

- Notion「Thank you for applying」规则/模型不一致，未改状态。
- Netflix「Complete Your Application」不是拒信。
- CBC Marketing 面试邀请不是 Google 的面试（第 55 行只记了 Google 确认）。
- 两封 NBA 确认因同一家两行，没有按岗位拆开补备注（两行状态已是 Applied）。
- 同一家多岗位对不上的确认（Affirm / Clay / Enova / Shure 等）、不在 tracker 里的公司，以及 LinkedIn / NYT 新闻、T-Mobile 问卷、Meta 建档等噪声。

代码侧已加别名 `CATL`=`宁德时代`、`FUTU`=`富途`，并忽略防诈骗「Unfortunately… scammers」，避免这两类再进复核。

## Workday 自主性（2026-11-14，试跑 2 之后）

### 17. 名字、电话区号、地点偏好、薪资、读研意向（已修 `f23a3f8`；薪资 `1c10067`、读研 `6a38dcf` 更早已修）

- Preferred First Name 一律 Ryan，Legal First Name 为 LinFeng，姓 Zhou；任何名字栏都不得写 "LinFeng (Ryan) Zhou"。识别靠字段所在分组标题（Preferred Name 区块）与 input id/name 中的 "prefer"，不只看标签（Workday 两处都叫 First Name）。
- 电话区号 / 来源「重复 chip」是读取器把 selectedItem 与它的 li 各读了一遍，已去重；国家全称 / 别名 / "+1" 视为同一选项。
- Preferred Location 1/2/3（含 "#2"、"Second choice"、"preferred office 3"）互不重复。
- 薪资取职位页公布区间的最小值；"实习后是否读研" = No。

### 18. 翻页不稳（已修 `debb2a7`）

- 晚翻页：点 Next 后页面晚到，之前的失败填充标为 `stale`，门禁忽略，不再误判卡住；新快照发现步骤标题已变就当已翻页，绝不再点 Next。
- Create Account 点了没反应（Salesforce run 1）：换方式最多再点 2 次；仍无变化则标记账号未确认并尝试 Sign In 一次。
- 弹出菜单挡住点击（Salesforce Field of Study）：每次填写前后关闭弹层，被拦截时重试。
- 学校 chip 未确认 / 专业选项未加载：等待 chip 或选项列表真的变化再判断。

### 19. 卡住页兜底（新增 `b5dde73`；试跑 3 后修正，见下）

正常重试用完后，每步最多 1 次、每岗位最多 3 次调用 deepseek-flash，读结构化快照（只含阻塞字段、错误文案、已尝试答案）提修复。修复只能落在阻塞字段上，经 rules.enforce、翻页前扫描、final_gate、SubmitGuard；不点任何按钮，绝不点 Submit；未被规则或原计划覆盖的必答题进 PENDING 交 Ryan。`APPLY_STUCK_FALLBACK=0` 关闭。记录在 metrics.json `stuck_fallback`。

**试跑 3 复盘（2026-11-15）：用 2 次、救回 0，已修。**
- HPE 第 3 步：sponsorship 文本框显示 "United States"，Workday 仍报「required and must have a value」（值没被页面 React 状态接收）。`already_has_value()` 看到框里有字就跳过，所以之后的重试和兜底都没真正重新输入；模型无论答什么都执行不到。修法：字段带错误时不再跳过；兜底识别「显示有值但报必填」= 提交失败，不调模型，直接清空后用真实按键重新输入（`mode="retype"`）。
- T-Mobile 第 4 步：「40 小时/周」Yes/No 下拉被毕业日期规则填 "May 2028"（不是选项）。兜底模型答对了 Yes，但 `enforce` 用规则值覆盖回 May 2028。修法：日期/薪资等格式类规则在下拉上给出的值不在选项里 = 规则误判，改用模型给出的、在选项里的答案（且 planner 答过此题）；否则 PENDING。
- 快照里每个阻塞字段新增 `last_attempt`（填的值 / 读回 / 是否成功 / 备注）和 `value_shown_but_rejected`；记录里保存发给模型的快照（参考 AIHawk 把执行结果回传模型、career-ops 7b 读回状态）。离线重放：HPE 0 次调用得到 retype；T-Mobile 1 次 deepseek 调用得到 Yes 并被执行。

### 20. 剩余风险

- 兜底和 item 2 的修复只在本地 mock 上测过，真实租户差异（自定义控件、iframe、多语言）未验证；本轮没有做真实干跑。
- Workday mock 测试变慢（每个约 60 秒，全套十几分钟）。
- #14 Ashby 工作授权「any employer」仍待定。
- 卡住时排查流程见 `docs/RUNBOOK_STUCK_JOB.md`。

## 试跑 3（2026-11-14）

### 21. HPE 31 国名单含中国被答 NO（已修 `f0dffd0`）
出口管制规则把「名单里任一国家的公民/护照」当成禁运题答 No；名单含 China (PRC) 时应答 Yes。试跑 3 那次因别的字段卡住没提交；试跑 1 HP IQ 是另一道政府雇佣题，不受影响。

### 22. 试跑 2 #13 Salesforce AI Research Incubator 只招硕博
新资格规则下会被 P2 排除；已提交，只能记录。

### 23. Workday 专业总回落 Mathematics（已修 `03de643`、`a7a70a4` 及之后）
诊断看到搜索结果在 Enter 后 >1.2 s 才出现，旧代码读到的是旧列表。已改为轮询等待结果，但 Panera 第 4 次仍回落 Mathematics，根因未完全确认（`_pick_one` 已加 debug 日志）。Highmark、Panera、CMU、Arch、Camping World ×2、T-Mobile ×2、BMS 都填了 Mathematics（在 Ryan 的回落链内，不算错，但不是首选）。

### 24. 敏感背景题口径（已定：一律 No，药检 Yes；`a7a70a4`）
需要 Ryan 定口径。

### 25. Hispanic / Latino：Ryan 确认答 No（`a7a70a4` 取代 fe8b083 的不愿透露规则）
Camping World #12 #14 已提交且答了 No。现在：有「不愿透露」选它，否则待 Ryan。

### 26. 「undergraduate university / major」被当成毕业日期（已修 `03de643`）
`graduat\w*` 匹配到 undergraduate。BMS 草稿受影响（未提交）。

## 试跑 4（2026-11-15，`/workspace/realtest/e2e-2026-11-16`）

### 27. 「Enter today's date to acknowledge」被标待决定（已修 `311f042`）
HUB International 合理便利声明下的日期确认题。现在填当天日期（America/New_York），不涉及出生日期。

### 28. 毕业日期下拉选项是「May/June 2028」，Yes/No 全职题被塞进 May 2028（已修 `85015f8`）
Tapestry。stuck_fallback 已经救回（模型给 May/June 2028 和 Yes），现在规则直接选含月份+年份的选项；Yes/No 选项保留模型的合法答案。

### 29. Workday 下拉读到上一个 prompt 的选项（已修 `4c065f3`）
GM：Degree 的「选项」读成 School prompt 的 ['Example University'] → 待决定。打开 listbox 前、收集选项后都先关闭残留弹层。

### 30. prompt chip 晚出现被判未确认，门禁拦下（已修 `e37c265`）
GM：School chip 就是 Example University，但等待结束后才出现。现在读回的 chips 正好是想要的值就算已填。

### 31. 收件确认邮件「Your application to … is in!」没被识别（已修 `dded460`）
GM 第 3 次运行点了一次 Submit，页面没确认（UNCONFIRMED，未重试）；00:45 ET 收到确认邮件，人工核实为已提交。

### 32. 待观察
- HUB、Tapestry 专业回落 Mathematics（日志：Statistics / Computer Science 都没找到）。未核实这两个租户是否真的没有 CS 选项（#23 相关）。
- Motorola「unrestricted employment authorization … any employer … unlimited duration?」答了 No（F-1 属实）；按 Ryan「any employer 措辞也答 Yes」的口径可能应答 Yes，待 Ryan 确认是否包括「无限期」措辞。已提交。

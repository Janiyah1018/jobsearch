# apply-v2 项目说明（当前约定）

自动投递流水线：P2 筛选岗位，P1 填表提交。代码在 box 的 `/workspace/apply-v2`，同步到电脑 `E:\自动投递工作流v2`。旧项目 `E:\自动投递工作` 只读，禁止修改或删除。

**某个岗位 PENDING / FAILED 需要接手时，先读 `docs/RUNBOOK_STUCK_JOB.md`（卡住岗位排查手册：证据位置、原因分类、安全干跑、修复与重跑、硬规则、电脑端配置）。**

更细的平台经验和待修问题见同目录下的 `platforms/`、`KNOWN_ISSUES.md`、`TRIAL_LOG.md`、`P2_DESIGN.md`。填表标准答案以 `memory/FORM_ANSWERS.md` 为准（2026-11-13 已对齐通勤、竞业、退伍军人、专业回退、无「最接近」回退等口径）。

## 流水线

1. **P2 选岗**（`src/apply/p2/`，不打开申请表、不提交）：抓取 feeds → 预过滤（去掉 Lever、已投过的同一岗位等）→ 只读拉取 Greenhouse / Ashby / Workday 的 JD → 资格判断 → 选方向和简历模板 → 文本拟合 → 排序。输出给 P1 的是「申请 URL + 选用的简历 PDF」。
2. **P1 填表提交**：
   1. `form_reader` 读出当前页所有字段；
   2. `rules.py` 按固定规则作答；
   3. `answer_planner.py` 补规则没覆盖的题（默认 DeepSeek `deepseek-flash`；`APPLY_LLM_BACKEND=openai` 可切回 OpenAI）；
   4. `form_filler` 填入并读回核对；
   5. 翻页前在新读取的页面上扫一遍必填项（含每条经历块）；Review 页先过项目级 `final_gate`（所有步骤按「步骤 + 标签」核对），再过调用方的 `confirm_submit`；之后只有 `SubmitGuard.click_submit()` 能点 Submit（`submit.attempted` 锁先写后点，同一岗位最多一次；点了没确认记 UNCONFIRMED，不重试）。

Workday 走 `workday.py` 的独立向导，不走通用翻页器。某一步正常重试后仍翻不过去时，有一次受限的 LLM 卡住页兜底（`stuck_fallback.py`，只改阻塞字段、走全部规则、不点任何按钮，见 RUNBOOK）。单个岗位的标准运行入口：`python -m apply.job_runner`（默认干跑；`--submit` 才点一次 Submit）；只读查看 Workday 草稿：`python -m apply.wd_peek`。Lever 在抓取阶段就被丢掉，P1 也不会打开 Lever 链接。

浏览器：有界面的 Chrome，`DISPLAY=:2`，持久配置 `/home/box/.apply-v2-profile`（可用 `APPLY_PROFILE_DIR` 覆盖）。同一时间只跑一个会话。

## 站立规则

- **禁止重复提交**。同一岗位最多点一次 Submit；点过但没有确认页，一律记「未提交」，`resubmit_safe=false`，不再自动重试。
- 状态三分：已提交 / 待决定 / 未提交。追踪表状态列按现有约定写英文 `Applied` 表示已提交。
- 只有雇主页出现明确成功确认（通常还有确认邮件）才写「已提交」。只在提交成功后截确认页，写入 Excel。
- 经历只填三段：PwC（IT Consulting Intern）、SDIC Securities、CMU HCII Research Assistant。Lucina 是个人项目，不是雇主，不写入经历或 Current Company。PwC、SDIC 是过往实习；lab 这条是在职：勾「I currently work here」，结束日期留空。
- 期望薪资：岗位页公布了薪资就用它，区间取最低值（`runner.adopt_jd_pay`）；没公布再按 Levels.fyi / 默认值。
- Current Company / Current Employer 填实验室名 **Augmented Design Capability Studio**（不写 CMU），当前职位 **Research Assistant**（Ryan 2026-11-14 定，`rules.CURRENT_COMPANY` / `CURRENT_TITLE`）。
- 毕业时间必须与当次上传的简历一致：2028 模板填 **2028 年 5 月**、年级 Junior；P2 选用 2029 版 SWE 简历（`SWE\Ryan Zhou Resume.pdf`）时填 **2029 年 6 月**、Sophomore。暑期实习最早入职仍是 2027 年 5 月 1 日。
- 竞业 / NDA / 保密协议类问题：答 **No**。
- 自愿自我认同的退伍军人题：选精确选项 **I AM NOT A VETERAN**，不要选「I IDENTIFY AS A VETERAN…」。
- 「是否使用 AI 填写本表」：留空，标待决定，由 Ryan 本人答。对雇主使用 AI 处理申请、AI 会议记录、AI 匹配的同意题：选择同意 / opt in。
- 验证码一律由 Ryan 在 box 上手动过，不自动重试 Submit。
- 出口管制：国籍 China（2006 年起），永久居留 Guinea-Bissau（2018 年起）；禁运国家：No。年满 18 岁：Yes（2006 年出生）。
- STEM 24 个月 OPT 延期资格：Yes。这与「目前是否在 OPT 期内」不是同一题。
- 专业没有完全对应选项时：先 Machine Learning（或最接近的 ML）；没有 ML 则按 **Statistics > Computer Science > Mathematics** 回退。`src` 已实现（`rules.major_choice`）。
- 「从哪里得知职位」：任何合理选项均可（Job Board / Other / LinkedIn / Indeed）。**不要**选 51 Job、104 Job Bank、Bosszhipin、MOKA 等明显不是来源的网站；Workday 在「Job Board」分组下没有 Other 时，不要选分组里的第一个叶子。
- 通勤 / 居住：现在是否住在通勤范围内、能否通勤、实习期间会不会在当地、愿不愿意搬迁 / 现场办公，对任何城市答 Yes（`src` 已实现）。搬迁补贴题不在此列。
- 下拉没有符合事实的选项时，不选「最接近」/ 第一个 / 唯一一个结果；必填记待决定。
- 成绩单：不上传；必填则其余填完后标待决定，由 Ryan 自己传。
- SSN、出生日期：永不填写；WOTC / 第三方评估问卷标待决定，不自动完成。
- 名字：法定名 LinFeng Zhou；**首选名（preferred first name）一律 Ryan**（Ryan 2026-11-14）。任何名字栏都不写「LinFeng (Ryan) Zhou」；Workday「I have a preferred name」勾选，Preferred Name 下的 First Name 填 Ryan（`rules.name_field_kind`）。
- 雇主 canary 词（例如 "Marigold"）不得出现在答案里。

## Excel 与账号

- 只在电脑上原地改两个正在用的文件，不拷到 box 再传回，不做任何备份（无 `.bak`、无 `*.new.xlsx`、无 `tracking\backups`）：
  - `E:\自动投递工作流v2\tracking\tech投递2027.xlsx`
  - `E:\自动投递工作流v2\tracking\公司账号.xlsx`
- 写完必须读回核对。只把**已提交**的岗位写入追踪表。
- 追踪表 N 列（Resume PDF / Submitted PDF）必须是指向归档副本的**相对路径**（正斜杠，空格写成 `%20`），例如：
  `../resumes/Tech/<Dir>/<Company>/<Job title> - <job id>/Ryan Zhou Resume.pdf`
  不要用 `file:///E:/求职/...` 这种绝对链接。P 列指向 `../runs/<platform>-<id>/submission-confirmation.png`。
- `公司账号.xlsx` 的密码列（PW）不得出现在日志、报告或终端里。
- ATS 账号：邮箱用 `ryanzhou@andrew.cmu.edu`。共用密码只存在 `/home/box/.secrets/apply-v2/workday-password.txt`（以及环境变量 `WORKDAY_PASSWORD`）。**只写路径，永远不要打印、记录或写出密码本身。** 网站拒绝该密码时，用网站推荐或按规则生成的密码，并立刻记入 `公司账号.xlsx`。

## 后端模型

答题模型默认 DeepSeek **`deepseek-flash`**（`answer_planner.OpenAIJSONClient`，OpenAI 兼容接口，`base_url=https://api.deepseek.com`，密钥环境变量 `DEEPSEEK_API_KEY`，可用 `DEEPSEEK_MODEL` 覆盖）。密钥不在聊天、日志或仓库里出现。`APPLY_LLM_BACKEND=openai` 切回 OpenAI `gpt-5.4`（`OPENAI_API_KEY` / `OPENAI_MODEL`）。每岗位的 tokens 与估算费用写在运行目录的 `metrics.json`（`src/apply/metrics.py`，按 DeepSeek 官方价格页 2026-11-14 的 deepseek-flash 价格，区分高峰/非高峰），汇总用 `python -m apply.metrics_summary <runs_root>`。

## 代码状态

2026-11-13 Ryan 让开始改代码。`KNOWN_ISSUES.md` 的 #1–#6、#9–#12 已在 `src` 修好，#7 部分（项目级门禁 + 翻页前必填扫描），每项的提交和测试见 `docs/PROGRESS.md`。`run_*.py` 试跑脚本保留作证据，不再是唯一实现。

向电脑同步代码或文档时：原地覆盖，不留 `.bak`，用 SHA256 核对；测试代码不同步。

## 文档索引

| 文件 | 内容 |
|---|---|
| `RUNBOOK_STUCK_JOB.md` | 卡住岗位排查手册（任何 agent 接手 PENDING/FAILED 时照做） |
| `platforms/workday.md` | Workday 试跑中沉淀的页面与提交经验 |
| `platforms/greenhouse.md` | Greenhouse |
| `platforms/ashby.md` | Ashby |
| `KNOWN_ISSUES.md` | 待修问题与证据 |
| `PROGRESS.md` | 2026-11-13 起改代码的逐项进度、提交号、待同步清单 |
| `TRIAL_LOG.md` | 批次 1–3 与 11-11/12 端到端试跑结果 |
| `P2_DESIGN.md` | P2 设计（已批准的排序规则） |
| `SYNC_README.md` | 代码同步与 Excel 原地写入 |
| `REFERENCE_PROJECTS_REVIEW.md` | 三个参考仓库的思路评估（只借思路，不抄代码） |
| `ACCEPTANCE_BATCH2-3.md` / `OPEN_QUESTIONS_2026-11-10.md` | 2026-11-10 的历史记录；其中部分建议已被后来的决定取代 |

## 仍待决定 / 待写回 skill

`memory/FORM_ANSWERS.md` 已于 2026-11-13 对齐。Job application form answers skill（只读）尚未同步这些新口径，修改建议见执行报告。

- （已定）Current Company：2026-11-14 起填 Augmented Design Capability Studio。之前 Affirm 等申请填的是 PwC，已提交，无法修改。

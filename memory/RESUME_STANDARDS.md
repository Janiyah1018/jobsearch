# 技术简历长期标准

建立日期：2026-10-27（美国东部时间）。范围：本求职项目的简历撰写、评审、修改和岗位定制。

## 用户明确要求

1. 必须使用 action verbs；要理解怎样选词和写句子，不能只机械换几个动词。
2. 为 ATS/AI 辅助筛选优化，命中目标岗位重点 skillsets，并用真实经历支持。
3. 研究技术简历写作网站，把有依据、可执行的要求用于之后每一版简历。

以上为项目长期偏好。以下为检索后形成的执行标准；岗位具体要求和用户后续指令优先。

岗位资料保存偏好：用户每天可能处理 10 多个岗位；具体 JD 默认只在当前对话使用，不逐岗保存原文或加入长期记忆。仅在用户明确要求保存时归档。

## 1. Action verbs：用动词表达准确贡献

- 每条经历/项目 bullet 从个人动作开始，不用 I / We，也避免 Responsible for、Worked on、Helped with 这类无法说明贡献的开头。
- 根据事实选动词，不为显得高级而夸大：设计用 Designed，实现用 Implemented，集成用 Integrated，定位问题用 Diagnosed，验证用 Validated，优化用 Optimized，部署用 Deployed。
- 可用词库：构建 Built / Developed / Implemented；改进 Optimized / Refactored / Reduced；交付 Automated / Deployed / Migrated；分析 Diagnosed / Analyzed / Evaluated；质量 Tested / Validated / Resolved；协作 Authored / Documented / Coordinated。
- Led 表示真实领导/主导，Architected 表示真实架构设计；不能把参与开发包装成带领团队或负责全局。
- 过去完成的动作使用过去时；持续进行的职责使用现在时。选择准确优先于刻意追求动词不重复。
- 写作骨架：动作 + 系统/问题/功能 + 方法/技术 + 结果或用途。它是检查工具，不要求每条都按同一语序写。
- 有数字就交代指标及口径：p95/p99、吞吐量、错误率、数据量、测试覆盖率、耗时、用户/使用团队数等。没有数字也可以写可核实的功能与交付成果。
- 禁止补造百分比、用户数、性能提升、收入效果；实验环境指标不能写成生产规模。

示意句（仅演示写法，不代表用户经历）：

弱：Worked on a backend API.

更具体：Implemented paginated search endpoints in FastAPI and PostgreSQL to support filtering and retrieval of product records.

若确有基准测试数据，可进一步补充测试条件和延迟变化；没有数据时保留功能性成果。

依据：Harvard 的 action verbs / 主动、具体、事实导向原则，以及 Gergely Orosz 的个人贡献与结果写法。上述词库及检查流程为本项目综合整理。

## 2. ATS / AI 筛选：技能命中与内容可读都要做

### 针对 JD 的固定工作流程

1. 读取目标岗位的实际 JD，不仅看职位名称；记录岗位链接和读取日期。
2. 拆分硬性资格、必备技能、加分技能、职责和公司背景，保留原文中的 AND / OR / examples 等关系。
3. 按岗位核心程度挑出技能：语言、框架、数据库、API、云平台、测试/交付、系统设计/算法、领域能力，以及具体协作要求。
4. 为每项技能找用户证据，标记“已有证据 / 需要确认 / 暂无证据”。没有事实支持的关键词不能加进简历冒充经验。
5. 把已有的核心技能放进 Skills；在 Experience / Projects 中说明在哪里、怎样使用，优先调整最相关的 bullet 和项目顺序。
6. 使用 JD 的标准技术名称和拼写；在有需要且不冗余时写全称及缩写，如 Continuous Integration / Continuous Delivery (CI/CD)。
7. 检查毕业时间、在校身份、地点、到岗时间、工作许可等资格。技术关键词不能替代申请资格；不猜测未写明的政策。

### 对筛选机制的准确理解

- ATS 是招聘管理系统，可能包含解析、关键词搜索、规则筛选和 AI 匹配等不同功能；不能笼统说所有系统都按一个 AI 分数淘汰。
- Greenhouse 的 Talent Filtering 官方文档明确写有关键词精确匹配、Required 的 AND 和 Preferred 的 OR 搜索。因此真实技能采用岗位标准术语是可执行的优化。
- 这一功能文档不能证明所有 ATS 都只做字面匹配，也不能证明某雇主启用了它，更不能据此推断实际筛选权重。
- 2026-10-31 补充核验：Greenhouse 的 Auto-reject 可按雇主配置的申请问题答案自动拒绝；这是申请规则，不等于简历关键词分数。其 Talent Matching 可用 AI 分析经历与岗位要求并识别语义相近项，官方说明该功能本身不自动推进或拒绝候选人。功能是否启用及雇主具体规则均不能从公开 JD 推定。
- 不承诺“保证过 ATS”，不用未经证实的 80%/90% 分数阈值，不隐藏关键词、不无限重复词、不用 prompt injection。

### 格式和解析检查

- 默认单栏，使用 Education、Experience、Projects、Skills 等标准标题；公司、职位、日期、学校信息明确。
- 联系方式放正文；避免依赖页眉、页脚、文本框、表格、分栏和图形传达核心内容。Greenhouse 官方将这些列为可能的解析问题。
- 优先遵守投递入口的文件类型与大小限制。无特殊要求时使用可选中文本的 PDF，保留 DOCX 等可编辑版本。
- 导出后检查复制/提取文字顺序、关键词是否完整、链接是否可用；申请系统提供自动填充时核对字段。
- 本地文本检查只是基础检查，不等于已经在雇主 ATS 上验证通过。

## 3. 技术简历网站的可采用要求

### Tech Interview Handbook

可采用：按岗位关键词定制；技能按类别组织；经历逆时间排列；项目写个人贡献并附有价值的代码/演示链接；精选最强的相关内容。

不机械照搬：该站关于“仅能用 Word/Google Docs”“必须至少两个项目”、用代码行数说明熟练度等建议，不作为本项目硬规则；关键词频率与系统经验推断的泛化描述没有作为可靠机制采纳。

### The Tech Resume Inside Out / A Good Tech Resume（Gergely Orosz）

可采用：说明个人贡献和影响；在具体经历中交代使用的技术；针对岗位调整叙述和内容顺序；保留详细母版，再按 JD 精简投递版。

适用边界：所读免费指南源于 2020 年，招聘市场背景不视为当前数据。关于数字与影响，仅采用真实、可核实部分，不采用夸大成果的暗示。

### 本项目综合执行

- bullet 要体现工程内容：具体功能/组件、实现方法、关键约束、质量或结果；技术栈清单本身不等于工程经验。
- 项目写解决的问题、个人实现及可核实成果，少写产品宣传；链接无法代替正文说明。
- Skills 与经历互相印证，避免写进面试无法解释的技术。
- 指标优先与岗位有关且有意义的指标，不为了有数字而堆代码行数。
- 实习/应届通常以一页为目标；篇幅不是通用筛选门槛，不能牺牲可读性。
- 学生的 Education 可靠前；更有说服力的相关经历应得到足够空间。Summary 是否保留取决于信息价值，不默认必写。
- 不按固定数量硬凑项目或 bullet，不给所有 SWE 岗位套同一技能清单。
- 用户于 2026-10-31 明确修正加粗方式：每条 bullet 的重点应是可独立读懂的“action verb + 关键贡献/对象/规模”，例如 **Authored four single-stock review reports**、**Built an Excel demand model**；不要只加粗 Excel demand model、earnings drivers 等孤立名词。优先把核心贡献放到句首；第二个重要贡献也应以完整动作短语表达，如 **identified key earnings drivers**，再接具体驱动因素。需要时先重写句子结构，再加粗；不能用整段加粗替代信息取舍。

## 交付前检查

- 每条 bullet 的开头动词准确，能看出个人做了什么吗？
- 主要 JD 技能是否有显式词语和实际证据？哪些仍需确认、哪些确实缺失？
- 是否说明技术实现、用途/结果和个人贡献，且没有编造指标？
- 技能、日期、职位、项目描述是否一致？
- 最相关的内容是否容易找到？文本提取、布局、链接是否已按实际产物检查？
- 清楚区分“做过的检查”和“无法验证的雇主筛选结果”。

## 检索来源

以下页面于 2026-10-27 检索并打开阅读：

1. [Harvard College Guide to Creating a Strong Resume](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/)：主动语言、action verbs、具体事实与结果。
2. [Greenhouse — Unsuccessful resume parse](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse)：解析与常见格式问题；页面标注更新于 2026-03-02。
3. [Greenhouse — Talent Filtering](https://support.greenhouse.io/hc/en-us/articles/27104809835291-Talent-Filtering)：关键词精确匹配及 AND / OR 搜索；页面标注更新于 2026-03-02。
4. [Tech Interview Handbook — Software engineer resume guide](https://www.techinterviewhandbook.org/resume/)：技术简历结构、技能、经历、项目和岗位定制。
5. [Gergely Orosz — A Good Tech Resume: Advice and Examples](https://thetechresume.com/A_Good_Tech_Resume.pdf)：个人贡献、技术背景、成果和按 JD 定制；免费指南原稿为 2020 年。
6. [Greenhouse — Auto-reject](https://support.greenhouse.io/hc/en-us/articles/360000653472-Auto-reject)：按申请问题答案配置自动拒绝规则，2026-10-31 核验。
7. [Greenhouse — Talent Matching Data Processing FAQ](https://support.greenhouse.io/hc/en-us/articles/41131616864283-Talent-Matching-Data-Processing-FAQ)：AI 匹配、语义相似项和辅助决策边界，2026-10-31 核验。

现有 `swe_jd_research` 文件可作为历史岗位研究背景；定制具体职位时仍需读取该职位 JD，不将历史样本频率视作 ATS 权重。

# 教材学习闭环产品架构

## 1. 产品目标

把当前的“教材下载器”升级为个人/家庭可自托管的学习平台：

```text
教材获取 → 内容结构化 → 知识点分析 → 课件/图解 → 练习与测评
    ↑                                              ↓
复习计划 ← 掌握度更新 ← 错题归因 ← 作答与反馈 ←──┘
```

核心对象不是 PDF，而是“学习者对知识点的掌握状态”。教材、课件、题目、错题和复习任务都应关联到稳定的知识点 ID。

## 2. 参考项目的取舍

### cn-math-taxonomy

借鉴：

- `Topic + Dependency` 的知识图谱模型；
- 稳定知识点 ID、领域、年级、章节、类型、掌握标准、诊断题；
- `topic → prerequisite` 的有向先修边；
- 答错后沿先修边回溯薄弱根因；
- 题目绑定知识点、难度、题型、解析和可验证表达式；
- 数据校验、孤立节点检查、题目覆盖率和答案复核流程。

限制：仓库主体为 **CC BY-NC 4.0**，不直接复制其知识点/题库数据到 MIT 或潜在商业产品。只重做通用模型与算法；若要导入数据，必须作为用户单独启用的非商业数据包并保留署名和许可证，商业化前另行授权。

### OpenMAIC

借鉴：

- 文档抽取 → 大纲确认 → 场景生成的分阶段管线；
- 课件由结构化 DSL/场景组成，而不是让模型直接写不可编辑的 PPT 二进制；
- slide、quiz、interactive、discussion、PBL 等场景类型；
- Provider/Model/Capability 分离，密钥只在服务端；
- 持久任务、事件流、取消/重试、崩溃恢复和产物版本；
- 生成前可审阅知识点/大纲，生成后可局部重做；
- PPTX、离线 HTML、资源包导出。

OpenMAIC 为 MIT，可在保留许可证声明的前提下复用部分实现；但其 Next.js/Node 单体架构不应整体嵌入本项目。优先借鉴契约和流水线，按 Python/FastAPI 后端重做。

### ChinaTextbookStudyFree

借鉴：

- 教材版本 → 单元 → 知识点 → 微课 → 练习的课程路径；
- `knowledge_point` 贯穿讲解、题目和复习；
- `core_concept / key_formula / tips / common_mistakes` 的知识卡结构；
- 正确、错误、未作答分离的评分与即时反馈；
- 多学习者档案、连续学习、内容版本升级时保留进度；
- 错题修正后提供可执行重试，避免死循环；
- 内容发布前的逐题审计、模型生成内容复核和资源完整性检查。

项目为 MIT，可复用通用代码，但教材内容、图片、音频和题库仍需逐项确认来源与分发权。

## 3. 建议产品边界

### 第一阶段定位

先做“单机 Docker、家庭内网、支持多个学习档案”的产品，不立即做互联网 SaaS：

- 一个部署可建多个学习者档案；
- 无公开注册、支付和班级管理；
- AI Key 由家长在服务端配置；
- 所有教材、解析结果、生成物和学习记录保存在 `/data`；
- 支持备份、导出和恢复。

这样能保持当前 Docker 产品的简单部署，同时数据模型从一开始支持未来账号化。

## 4. 总体技术架构

```text
React / TypeScript / Vite
  ├─ 教材库与阅读器
  ├─ 知识地图
  ├─ 学习工作台（讲解/图解/课件）
  ├─ 练习与即时反馈
  ├─ 错题本
  └─ 今日复习
            │ REST + SSE
FastAPI
  ├─ Catalog / Download（现有）
  ├─ Textbook Ingestion
  ├─ Knowledge Graph
  ├─ Content Generation
  ├─ Question Bank / Grading
  ├─ Learner Model
  ├─ Review Scheduler
  └─ AI Provider Gateway
            │
  SQLite + 文件/对象目录 + 后台任务队列
```

课件生成由 FastAPI 调用 `pi-agent/generate.mjs` 中的 Pi Agent SDK，显式加载改编后的 `teaching-animation` 技能及帧示例。Pi 会话只保存在内存中，不加载工作区配置或工具。模型输出经 Python 校验后保存为课件场景 JSON，由在线预览和离线 HTML 渲染器解释；模型不提供 HTML、SVG 或脚本。旧的线段图场景继续由原渲染器处理。

### 存储选择

MVP 使用 SQLite（WAL 模式）而不是继续扩展 JSON：

- 单容器部署无需额外数据库；
- 事务保证作答、错题、掌握度和复习任务一致更新；
- 支持外键、索引、迁移与备份；
- 后续 SaaS 可通过 Repository 接口迁移 PostgreSQL。

大文件仍放 `/data/assets`，SQLite 只记录元数据、哈希和相对路径。

### 后台任务

MVP 用 SQLite 持久任务表 + 进程内 worker：

- 任务状态：`queued/running/waiting_review/succeeded/failed/cancelled`；
- 每一步写 checkpoint、事件和产物；
- 容器重启后恢复 queued/running；
- SSE 推送事件，React Query 负责最终状态同步；
- 后续再替换为 Redis/Celery，不在第一阶段引入额外服务。

## 5. 领域模型

### 教材与内容定位

- `textbooks`：教材身份（学段、年级、学科、版本、册次、来源）；
- `textbook_files`：原 PDF/音频及 SHA-256；
- `chapters`：章/节层级；
- `content_blocks`：页码范围内的文本、公式、图片、表格；
- `source_refs`：任何知识点/课件/题目的教材证据（页码、块 ID、原文摘要）。

必须保留页码证据，AI 生成内容才能回到教材核验。

### 知识图谱

- `knowledge_points`：稳定 ID、名称、领域、类型、描述、掌握标准、状态；
- `knowledge_point_sources`：知识点对应教材章节/页码及置信度；
- `knowledge_edges`：`prerequisite/part_of/related_to/next`；
- `curriculum_mappings`：课标条目与对齐置信度；
- `knowledge_revisions`：每次 AI 分析、人工修改和发布记录。

知识点状态：`draft → reviewed → published → deprecated`。AI 结果不可直接发布。

### 学习内容

- `learning_artifacts`：`note/diagram/slides/interactive/audio/video`；
- `artifact_scenes`：结构化场景 DSL；
- `artifact_sources`：教材证据和知识点；
- `artifact_revisions`：提示词、模型、输入哈希、输出版本、审核状态。

课件先生成结构化 JSON，再由前端渲染；PPTX/图片只是导出格式。

### 题库与作答

- `questions`：题干、题型、难度、答案规范、解析、状态；
- `question_options`：选择项及错误选项对应的 misconception；
- `question_knowledge_points`：主知识点、次知识点、权重；
- `question_sources`：教材证据；
- `question_versions`：内容变化后仍能解释历史作答；
- `attempts`：学习者答案、正确性、耗时、提示次数、置信度；
- `attempt_events`：查看提示、改答案、提交等过程事件。

题目发布状态同样为 `draft/reviewed/published/rejected`。数值题可做确定性校验；开放题使用规则 + LLM 评分，但必须标示评分来源。

### 学习者、掌握度和错题

- `learner_profiles`：家庭内多个学习者；
- `mastery_states`：学习者 × 知识点，保存 `probability/evidence_count/last_practiced`；
- `misconceptions`：可复用错误模式；
- `mistake_records`：某次错误、根因知识点、状态、重做次数；
- `review_items`：间隔复习状态（due、interval、ease、stability、difficulty）；
- `study_sessions`：一次学习闭环的聚合记录。

“错题”不是复制一份题，而是不可变的错误事件；题目后续修订不会抹掉当时的错误证据。

## 6. AI 管线

### 教材入库

1. 读取 PDF 书签、目录和页码；
2. 提取文本、公式、图片和版面块；
3. 章节切分并建立页码证据；
4. 生成内容质量报告（扫描件、缺页、乱码、OCR 需求）；
5. 人工确认章节树。

MVP 先使用 PyMuPDF 文本/图片抽取；扫描版再按需接 MinerU/OCR，避免镜像一开始膨胀。

### 知识点分析

1. 按章节分块召回教材内容；
2. LLM 按 JSON Schema 提取候选知识点；
3. 实体归一化和章节内去重；
4. 生成先修边与掌握标准；
5. 规则校验：稳定 ID、无环、非孤立、证据页存在；
6. 人工审阅后发布。

禁止模型仅凭常识生成无来源知识点；每个教材派生节点至少要有一个 `source_ref`。

### 课件/图解

1. 选择知识点和学习者年级；
2. 生成教学大纲并确认；
3. 生成 `explain/example/diagram/checkpoint/summary` 场景；
4. 图解优先使用受控 DSL（流程图、数轴、几何、表格、公式）；
5. 必要时调用图片生成 provider；
6. 校验引用、公式、场景长度后进入审核；
7. 导出 HTML/PDF/PPTX。

### 题目生成

1. 输入知识点、掌握标准、教材证据、题型和难度蓝图；
2. 生成题目、答案、解析、错误选项及 misconception；
3. 规则检查与去重；
4. 数值/选择题确定性验证；
5. 第二模型独立作答交叉验证；
6. 人工抽检/审核后发布。

题目生成和题目发布必须是两个动作。

### 错题归因和复习

1. 提交作答，记录原始答案；
2. 根据错误选项、解题过程或 LLM 解释得到候选 misconception；
3. 映射到当前知识点及先修图根因；
4. 更新 mastery；
5. 为薄弱知识点生成复习卡和重做题；
6. 调度到今日复习；
7. 复习结果再次更新 mastery，形成闭环。

## 7. 掌握度与复习算法

MVP 不需要一开始实现复杂 IRT：

- 初始掌握度 0.35；
- 按题目难度、是否正确、提示、耗时更新 Beta 分布；
- 主知识点权重 1.0，次知识点权重 0.3；
- 连续两次正确才能把错题标为 resolved；
- 先修知识点的低掌握度限制上层知识点的“已掌握”展示；
- 复习调度使用 FSRS，可采用独立实现并保存 stability/difficulty/due；
- 新题、错题重做、知识卡复习都统一为 review item。

数据积累后再引入 BKT/IRT，不把未经验证的模型复杂度放进 MVP。

## 8. API 与前端信息架构

### 后端路由

```text
/api/textbooks                 教材与入库
/api/ingestion-jobs            解析任务与事件
/api/knowledge-points          知识点 CRUD/审核
/api/knowledge-graph           先修图
/api/artifacts                 课件/图解及版本
/api/questions                 题库/审核
/api/learners                  学习档案
/api/study-sessions            学习会话
/api/attempts                  作答与评分
/api/mistakes                  错题与归因
/api/reviews                   今日复习与调度
/api/ai/providers              Provider/模型能力配置
```

### React 导航

- **首页**：今日任务、连续学习、掌握概览；
- **教材**：现有浏览/下载合并为教材来源与本地教材；
- **知识地图**：章节树、知识图谱、审核队列；
- **学习**：知识卡、图解和课件播放器；
- **练习**：按章节/知识点/薄弱项组卷；
- **错题本**：错误模式、根因和重做；
- **复习**：今日到期队列；
- **生成中心**：AI 任务、产物与审核；
- **设置**：模型 Provider、教材凭据、备份。

移动底栏只放：首页、教材、学习、练习、复习；其余进入“更多”。

## 9. 分阶段实施

### Phase 0：数据底座

- 引入 SQLite、迁移工具、Repository 层；
- 把 records/settings 元数据迁移进数据库，文件路径保持兼容；
- 建教材、章节、学习者、任务、事件和版本基础表；
- 提供 JSON → SQLite 一次性迁移及完整备份恢复。

验收：现有 3 本教材/下载记录无损迁移；容器重建、升级、回滚可验证。

### Phase 1：教材结构化 + 知识点审核（第一个可用 MVP）

- PDF 章节/页码文本抽取；
- 单教材知识点分析任务；
- 知识点列表和教材证据查看；
- 人工编辑、合并、审核、发布；
- 简单章节知识地图。

验收：选一本数学教材，能从章节生成带页码证据的知识点草稿，人工审核后发布；所有输出可追溯到原页。

### Phase 2：知识卡 + 图解/课件

- Provider 配置与模型槽位；
- 结构化教学大纲；
- 知识卡、流程图/数轴/公式/几何图 DSL；
- 场景播放器与局部重生成；
- HTML/PDF 导出，PPTX 后置。

验收：一个已发布知识点可以生成、编辑、审核并播放 5–8 个教学场景。

### Phase 3：题库 + 练习

- 难度蓝图和题型模板；
- 生成、确定性校验、独立作答复核、审核；
- 练习会话、即时反馈、解析；
- 题目版本和内容审计。

验收：每知识点至少 6 道已审核题，基础/标准/进阶均覆盖；数值题自动核验无 mismatch。

### Phase 4：错题 + 掌握度 + 复习闭环

- 多学习者档案；
- attempt/mistake/mastery 模型；
- 先修根因回溯；
- FSRS 今日复习；
- 学习报告和家长视图。

验收：一次错误能形成错题记录、影响知识点掌握度、创建到期复习，并在连续正确后闭环解决。

### Phase 5：增强能力

- OCR/MinerU、语音讲解、互动场景；
- PPTX/离线资源包；
- RAG 问答与 AI 教师；
- PostgreSQL、账号与跨设备同步；
- 教师/班级内容协作。

## 10. 关键风险

1. **内容正确性**：AI 生成知识点和题目必须审核、版本化、可追溯，不能直接面向学生发布。
2. **教材版权**：只处理用户合法获得的教材；默认不对外共享原页、提取全文和生成资源包。
3. **许可证**：cn-math-taxonomy 数据不得直接并入 MIT/商业发行；参考算法但自建数据。
4. **模型成本**：章节抽取、课件和题库分槽位配置；缓存输入哈希，局部重做，设置预算上限。
5. **单容器可靠性**：SQLite WAL、定期在线备份、持久任务和幂等步骤是前置要求。
6. **知识点 ID 稳定性**：发布后禁止修改 ID；合并/废弃通过 alias/revision 表处理。
7. **题目污染**：模型生成题必须独立复核；错答案会反向污染掌握度和复习计划。

## 11. 推荐下一步

不要同时实现六段闭环。下一次开发应只做 **Phase 0 + Phase 1 的垂直切片**：

1. SQLite 与迁移框架；
2. 学习者（先默认档案）、教材、章节、知识点、来源证据、AI 任务表；
3. PyMuPDF 章节/页文本抽取；
4. OpenAI-compatible Provider 配置；
5. 一章知识点分析；
6. React 知识点审核页；
7. 发布后展示章节知识地图。

这条切片打通“教材 → 知识点”，并为后续课件、题目、错题与复习建立正确数据底座。

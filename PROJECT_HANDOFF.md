# PROJECT_HANDOFF.md

# Market Discovery Engine 项目交接说明

版本：V0.1 Handoff  
日期：2026-09-24

---

## 1. 这份文档的用途

这份文档用于把已经完成的上游项目 **AI Scenario Map V0.1** 的关键背景、已经确认的设计、数据接口、使用方式和下一阶段目标，交接给新的 **Market Discovery Engine** 项目和新的 Codex / ChatGPT 对话。

目标是：

- 新项目不需要重新阅读旧对话；
- 不重新设计已经完成的 AI Scenario Map；
- 不重复开发上游任务地图、原子任务、AI能力和场景生成；
- 从标准化的 AI 使用场景数据直接进入市场发现；
- 让两个项目保持独立、可版本化、可替换。

---

# 2. 总体目标

整个系统的长期目标不是只生成 AI 使用场景，而是：

```text
AI 使用领域
↓
真实工作任务
↓
原子任务
↓
AI 可以介入的工作
↓
AI 使用场景
↓
人群
↓
真实痛点
↓
当前解决方式
↓
现有产品 / 服务
↓
付费 / 交易证据
↓
市场机会
```

当前已经完成前半段：

```text
工作领域
↓
工作地图
↓
原子任务
↓
AI 能力
↓
AI 使用场景
```

新的 Market Discovery Engine 负责后半段：

```text
AI 使用场景
↓
目标人群
↓
痛点
↓
当前解决方式
↓
已有解决方案
↓
真实市场证据
↓
付费 / 交易证据
↓
市场机会卡
```

---

# 3. 已完成的上游项目

上游项目名称：

```text
ai-scenario-map
```

当前稳定版本：

```text
AI Scenario Map V0.1
Git tag: v0.1
```

状态：

```text
已真实验收
已本地 Git 冻结
工作区 clean
未 Push
未配置 GitHub Remote
```

完整测试：

```text
138 tests passed
```

---

# 4. AI Scenario Map V0.1 已经实现什么

## 4.1 Task Map Engine

输入一个工作领域，例如：

```text
客服
销售
营销
财务
```

生成：

```text
领域
↓
一级工作模块
↓
工作任务
↓
原子任务
```

核心设计：

- Domain Decomposer
- Task Decomposer
- Atomic Task Judge
- TaskTreePipeline
- 断点续跑
- Codex One-Click Mode

原子任务必须尽量具有：

```text
明确输入
明确动作
明确输出
可独立描述
继续拆分主要进入操作步骤
```

---

## 4.2 原子任务独立导出

Task Map Engine 的结果是独立数据资产，不依赖 AI 使用场景。

主要导出：

```text
task_tree.json
atomic_tasks.json
atomic_tasks.csv
task_map.md
export_summary.json
```

原子任务可以独立用于：

- SOP
- 培训
- 岗位设计
- 自动化机会
- 软件机会
- Agent 设计
- 外包机会
- 其他任务研究

---

## 4.3 Codex One-Click Task Map

已经实现用户一句话使用：

```text
生成原子任务库：客服
```

Codex 自动：

```text
读取 AGENTS.md
↓
启动 TaskMapRunner
↓
生成 / 处理 Manual Request
↓
自己写结构化 Response
↓
自动 Resume
↓
直到完整任务树完成
↓
自动导出
```

用户不需要逐个处理 Request。

---

## 4.4 AI Capability Mapper V0.1

输入：

```text
Atomic Task
```

判断：

```text
AI 是否适用
AI 在哪个环节介入
AI 使用什么能力
AI 具体做什么
AI 需要什么输入
AI 产生什么输出
```

固定七类 AI 能力：

```text
获取
读取
分析
生成
沟通
执行
监控
```

原则：

```text
AI Capability ≠ 工具名称
普通自动化 ≠ AI
不是每个任务都必须适用 AI
```

---

## 4.5 AI Scenario Generator V0.1

输入：

```text
Atomic Task
+
AI Capability Result
```

输出：

```text
AI 使用场景
```

一个场景至少包含：

```text
role
trigger_context
goal
work_task
input
work_actions
ai_intervention
ai_capabilities
output
human_review
source_node_path
```

V0.1 默认：

```text
每个 AI applicable Atomic Task
优先生成 1 个 canonical scenario
```

不通过换行业、地区、角色名称或工具名称机械扩充场景数量。

---

# 5. 已完成的真实“客服”验收

真实新领域：

```text
客服
```

不是 Sales Golden Fixture。

## 5.1 Task Map

结果：

```text
总节点：46
一级模块：8
原子任务：37
未解决节点：0
最大深度：2
```

一级模块：

```text
接收与分流客户请求
解答咨询与指导使用
排查与解决服务问题
处理交易与售后请求
处理投诉与争议
跟进未结事项与跨团队协作
维护服务记录与知识
分析反馈与改进服务
```

---

## 5.2 AI Capability Map

37 个原子任务中：

```text
AI 适用：29
AI 不适用：8
```

能力出现次数：

```text
获取：0
读取：7
分析：20
生成：7
沟通：8
执行：2
监控：0
```

关键设计原则已被实际验证：

- 不会强行让所有任务使用 AI；
- 确定性流程、统计、简单规则任务可以判定 AI 不适用；
- “沟通”不等于简单生成文本；
- “执行”必须考虑授权和系统边界；
- 不为了凑能力强行增加“获取 / 监控”。

---

## 5.3 AI Scenario Map

最终：

```text
37 个原子任务
29 个 AI applicable
29 个 AI Scenario
8 个 AI not applicable
```

每个场景都来源于真实 Atomic Task 和对应 Capability Mapping。

示例场景结构：

```text
原子任务：
提取客户诉求并形成受理摘要

角色：
客服专员

触发情境：
客户发来多轮描述，客服准备建立本次受理记录。

目标：
形成准确的受理摘要。

AI能力：
读取；生成

AI介入：
读取客户来讯和上下文，
识别核心诉求、关键事实和缺失信息，
再生成中立、可供后续处理的摘要草稿。

输出：
请求摘要

人工复核：
客服核对事实、不确定点和缺失信息。
```

---

# 6. 人类可读展示层已经完成

最终 AI Scenario Map 不只输出 JSON。

已经实现：

```text
ai_scenario_map.xlsx
scenario_overview.csv
```

Excel 包含四个 Sheet：

```text
1. 场景总览
2. 场景详情
3. AI不适用任务
4. 统计概览
```

用途：

### 场景总览
快速扫整个领域的 AI 使用场景。

### 场景详情
深入查看单条场景完整信息。

### AI不适用任务
识别更适合普通自动化 / 规则系统 / 统计计算 / 人工处理的任务。

### 统计概览
查看整个领域的任务与 AI 能力分布。

---

# 7. 上游项目的使用方式

对于一个新领域，当前用户只需要记住三句话：

```text
生成原子任务库：<领域>
```

然后：

```text
生成AI能力地图：<领域>
```

然后：

```text
生成AI使用场景地图：<领域>
```

最终人主要查看：

```text
ai_scenario_map.xlsx
```

程序之间主要使用：

```text
ai_scenarios.json
```

---

# 8. 上游项目当前冻结原则

AI Scenario Map V0.1 已经冻结。

Market Discovery Engine 开发过程中：

不要修改上游项目。

不要在新项目中重新实现：

```text
Domain Decomposer
Task Decomposer
Atomic Judge
Task Map Engine
AI Capability Mapper
AI Scenario Generator
Scenario Presentation Layer
```

如果市场研究阶段发现上游数据存在问题：

先记录问题。

只有出现重复、系统性、影响多个领域的上游错误时，
才单独回到 ai-scenario-map 项目升级新版本。

不要为了 Market Discovery 的局部需求直接破坏 V0.1。

---

# 9. 两个项目的边界

推荐目录：

```text
AI项目/
│
├── ai-scenario-map/
│   └── 已冻结 v0.1
│
└── market-discovery-engine/
    └── 新项目
```

两个项目建议：

```text
独立文件夹
独立 Git Repository
独立 AGENTS.md
独立 tests
独立 prompts
独立版本号
独立 Codex 对话
```

通过标准数据文件连接。

---

# 10. Market Discovery Engine 的标准上游输入

优先使用：

```text
ai_scenarios.json
```

不要用 Excel 作为程序主输入。

Excel 是给人看的。

JSON 是给 Market Discovery Engine 使用的。

Market Discovery Engine 应能够读取至少这些场景字段：

```text
scenario_id
run_id
atomic_task_id
role
trigger_context
goal
work_task
input
work_actions
ai_intervention
ai_capabilities
output
human_review
source_node_path
prompt_version
validation_status
```

如果上游实际 JSON 字段存在小差异，应以真实 V0.1 Schema 为准。

不要为了新项目修改上游 Schema。

---

# 11. Market Discovery Engine 的目标

Market Discovery Engine 不是继续“生成更多 AI 场景”。

它需要回答：

```text
这个 AI 使用场景，
到底有没有真实市场？
```

最终需要逐步找到：

```text
1. 谁在做这项工作？
2. 哪类人 / 企业痛点最强？
3. 他们现在怎么完成？
4. 当前替代方案是什么？
5. 已经有什么产品 / 服务？
6. 有什么真实用户抱怨 / 需求？
7. 有什么价格信息？
8. 有什么购买、采购、订阅或交易证据？
9. 这个场景是否值得继续作为创业机会研究？
```

---

# 12. 最重要的原则：假设与证据必须分开

从 Market Discovery 阶段开始：

```text
LLM 不再是市场事实来源。
```

模型可以生成：

```text
人群假设
痛点假设
搜索方向
搜索关键词
证据需求
```

但不能因为模型说：

```text
“客服团队有这个痛点”
```

就把它当成真实市场证据。

必须进一步寻找外部证据。

---

# 13. 建议区分两类字段

## Hypothesis / 假设

例如：

```text
潜在人群
潜在痛点
可能的替代方案
可能的购买动机
可能的搜索词
```

这些可以由 LLM 推理产生。

## Evidence / 证据

例如：

```text
真实用户抱怨
产品官网
价格页
客户案例
招聘需求
采购信息
服务报价
软件评论
付费用户反馈
合同 / 订单 / GMV / 收入等公开交易信号
```

这些必须来自真实来源。

---

# 14. Market Discovery 的潜在信息来源

未来可能研究的公开来源包括：

```text
Google / 百度
B站
小红书
抖音
Reddit
知乎
微信公众号
产品官网
SaaS 定价页
软件评论网站
招聘网站
电商平台
服务平台
公开采购 / 招标
行业论坛
案例页
公开财报 / 收入数据
```

V0.1 不要求一次接入全部平台。

需要从最小可行流程开始。

---

# 15. 建议的 Market Discovery 工作流方向

这部分只是当前已确认的方向，不是最终代码架构。

```text
AI Scenario
↓
Market Research Seed
↓
Audience Hypothesis
↓
Pain Hypothesis
↓
Search Query Plan
↓
Evidence Collection
↓
Evidence Extraction
↓
Solution Landscape
↓
Pricing / Payment Evidence
↓
Market Opportunity Card
```

其中：

### Market Research Seed

把一个 AI Scenario 转成适合市场研究的入口，例如：

```text
场景
潜在人群候选
痛点假设
替代方案假设
搜索关键词
需要寻找的证据类型
```

注意：

痛点在这一阶段只能叫：

```text
痛点假设
```

只有被外部证据支持以后，才能升级为：

```text
已验证痛点
```

---

# 16. Market Discovery 最终希望输出什么

最终目标不是一堆网页或搜索结果。

建议形成结构化：

```text
Market Opportunity Card
```

至少需要能够回答：

```text
AI 使用场景
目标人群
真实工作背景
已验证痛点
当前解决方式
现有解决方案
价格信息
付费 / 交易证据
证据来源
证据时间
证据强弱
未验证假设
下一步验证建议
```

是否需要“机会评分”目前尚未确认。

第一版不要急着做总分。

---

# 17. Market Discovery V0.1 暂时不要做什么

新项目第一阶段不要立刻做：

```text
复杂 Opportunity Score
自动判断“值得创业 / 不值得创业”
几十个平台爬虫
全自动商业决策
大规模行业批处理
复杂多 Agent 系统
```

优先目标：

```text
把一个 AI Scenario
稳定地变成
一张有真实证据的 Market Opportunity Card
```

先跑通一个场景，再扩展。

---

# 18. 推荐的第一个真实研究场景

可以继续使用客服场景作为上游样例。

推荐第一个研究：

```text
AI提取客户诉求并形成受理摘要
```

原因：

- 场景定义清楚；
- 人群容易定位；
- 当前已有客服软件和 AI Copilot 市场；
- 容易寻找产品、价格、评论和客户案例；
- 适合验证“场景 → 人群 → 痛点 → 解决方案 → 付钱证据”的完整流程。

但新项目不应把客服写死。

它必须能处理任意合法 AI Scenario。

---

# 19. 新项目应该先做什么

不要一开始写代码。

建议新 ChatGPT / Codex 对话先完成：

```text
Phase 0 — Market Discovery Architecture
```

优先回答：

```text
1. Market Discovery Engine 的精确目标是什么？
2. 单条 AI Scenario 如何成为 Market Research Seed？
3. 什么叫 Audience？
4. 什么叫 Pain Hypothesis？
5. 什么叫 Verified Pain？
6. 什么才算 Solution Evidence？
7. 什么才算 Payment / Transaction Evidence？
8. Evidence 应如何保存和追溯？
9. 最终 Market Opportunity Card 长什么样？
10. V0.1 最小闭环是什么？
```

先定义这些，再编码。

---

# 20. 新项目推荐初始目录

尚未要求立即创建，仅作为建议：

```text
market-discovery-engine/
│
├── AGENTS.md
├── README.md
├── PROJECT_HANDOFF.md
├── pyproject.toml
│
├── prompts/
├── src/
├── tests/
├── inputs/
│   └── scenarios/
├── data/
│   └── runs/
├── outputs/
└── docs/
```

---

# 21. 新项目的数据入口建议

例如：

```text
inputs/scenarios/customer-service-ai-scenarios.json
```

来源：

```text
ai-scenario-map
↓
ai_scenarios.json
```

Market Discovery Engine 不应修改原始输入。

每次研究建立独立：

```text
run_id
```

保存：

```text
研究输入快照
搜索计划
原始证据
结构化证据
最终机会卡
```

---

# 22. 证据可追溯原则

未来每个重要市场结论都应该尽可能能回答：

```text
这个结论从哪里来的？
什么时候采集的？
原文 / 页面是什么？
支持哪个痛点 / 解决方案 / 付费判断？
```

不要只保存模型总结。

建议未来 evidence 至少关联：

```text
evidence_id
source_type
source_url
source_title
published_at / captured_at
excerpt / structured_fact
supports
notes
```

具体 Schema 下一阶段设计。

---

# 23. 新对话必须继承的核心原则

请牢牢记住以下原则：

### 原则 1
工作地图和 AI 场景已经完成，不重新做。

### 原则 2
Market Discovery 从 AI Scenario 开始。

### 原则 3
假设和真实证据严格分开。

### 原则 4
LLM 可以帮助研究，但不是市场事实来源。

### 原则 5
付费证据必须尽量来自真实市场。

### 原则 6
一个结论必须可追溯到 Evidence。

### 原则 7
先跑通单场景最小闭环，再批量。

### 原则 8
不要为了“完整系统”提前搭复杂多 Agent 架构。

### 原则 9
V0.1 优先解决“真实市场是否存在”，不是做漂亮评分。

### 原则 10
最终要服务人的创业判断，而不是替人做最终商业决策。

---

# 24. 当前项目之间的关系

最终结构：

```text
Project 01
AI Scenario Map V0.1
已完成 / 已冻结
        ↓
ai_scenarios.json
        ↓
Project 02
Market Discovery Engine
待开发
        ↓
Market Opportunity Cards
        ↓
未来可选 Project 03
Opportunity Evaluation / Project Validation
```

Market Discovery Engine 不应和上游项目强耦合。

未来即使 AI Scenario Map 升级，
或者 Market Discovery 接收别的研究输入，
两个项目仍可以独立发展。

---

# 25. 新 ChatGPT 对话启动词

新开 ChatGPT 对话以后，可以直接发送：

> 我们现在开始一个新的项目：Market Discovery Engine。  
> 上游项目 AI Scenario Map V0.1 已经完成并冻结，Git tag 为 v0.1。  
> 我会提供 PROJECT_HANDOFF.md，请把它作为项目背景和已经确认的设计边界。  
> 不要重新设计上游的 Task Map、Atomic Task、AI Capability 或 AI Scenario。  
> Market Discovery 从 ai_scenarios.json 中的 AI Scenario 开始。  
> 我们的长期目标是从 AI 使用场景找到：人群、真实痛点、当前解决方案、真实付费/交易证据，并形成可追溯的 Market Opportunity Card。  
> 现在先不要写代码。请先和我一起设计 Market Discovery Engine V0.1 的目标、输入、输出、证据标准和最小闭环。

---

# 26. 新 Codex 项目启动词

新建：

```text
market-discovery-engine
```

并把本文件放到项目根目录后，

新 Codex 对话首先输入：

> 请先读取 PROJECT_HANDOFF.md。  
> 这是一个全新的 Market Discovery Engine 项目。  
> 上游 AI Scenario Map V0.1 已经完成并冻结，不要修改或重新实现。  
> 本阶段先做 Phase 0 架构设计，不要写业务代码。  
> 请先根据交接文档总结：  
> 1. 上游已经提供什么  
> 2. Market Discovery 应该从哪里开始  
> 3. V0.1 最小闭环应该解决什么  
> 4. 还有哪些关键设计问题必须先明确  
> 然后停止，等待下一步。

---

# 27. 当前交接结论

AI Scenario Map V0.1 已经达到可用状态。

现在不再继续扩展上游生成器。

下一阶段正式进入：

```text
Market Discovery Engine
```

第一目标不是“搜很多信息”，而是：

> **让一个具体 AI 使用场景，能够通过真实市场证据，被验证为一个真实存在或不存在的市场需求。**


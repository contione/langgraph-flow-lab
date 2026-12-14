# 21 天实战计划：动态配置驱动的 LangGraph + Pydantic AI 业务工作流引擎

> 每天 30~60 分钟，1 天 1 个独立分支 + 详细文档（`docs/days/day-XX.md`），默认用 `deepseek-v4-flash` 实测，打造可落地真实业务的动态 AI 状态机引擎 `flow-lab`。

---

## Phase 1：流程 DSL 与动态图编译器（Day 1 – Day 5）

### Day 1：流程 DSL 设计（Pydantic Schema）与 YAML 加载器
- **目标**：定义 `WorkflowSpec`、`NodeSpec`、`EdgeSpec` 强类型模型，校验 YAML 流程合法性（起止节点、无悬空引用、无非法节点类型）。
- **产出**：`flow-lab validate workflows/demo_approval.yaml` + 单元测试。

### Day 2：全局 State 模型与模板变量渲染（`{{inputs.x}}` / `{{vars.node.field}}`）
- **目标**：设计克制且清晰的 `WorkflowState`（`inputs`、`vars`、`messages`、`trace`），实现安全的变量插值器。
- **产出**：支持下游节点引用上游任意结构化字段。

### Day 3：动态 `GraphCompiler`——把 YAML 编译为 LangGraph `StateGraph`
- **目标**：编写核心编译器，动态调用 `add_node`、`add_edge`、`START`/`END`，跑通线性多节点状态机。
- **产出**：`flow-lab run workflows/demo_approval.yaml` 跑通最小闭环。

### Day 4：接入 Pydantic AI 多模型工厂（DeepSeek / GPT / Claude / Kimi）
- **目标**：让每个 YAML 节点都能独立指定 `model`、`base_url`、`api_key_env`、`temperature`、`max_tokens`。
- **产出**：同一条流程里，分类节点用 `deepseek-v4-flash`，复杂推理节点用强模型。

### Day 5：实现第一个 `llm` 原子节点（含强类型结构化输出）
- **目标**：支持在 YAML 中声明 `output_schema`，节点内调用 Pydantic AI 返回严格 JSON 并自动写入 `state.vars[node_id]`。
- **产出**：用 `deepseek-v4-flash` 跑通工单意图分类结构化输出。

---

## Phase 2：分支、循环与多样化原子节点（Day 6 – Day 11）

### Day 6：安全条件路由（`router` 节点 + `add_conditional_edges`）
- **目标**：实现两种条件边：① 安全规则比较（`==` / `!=` / `>` / `in`，绝不裸用 `eval`）；② LLM 枚举路由。
- **产出**：高风险工单走人工审批，低风险工单走自动处理。

### Day 7：确定性节点——`http` 与 `python` 工具节点
- **目标**：支持在流程中插入外部 HTTP Webhook/API 调用或本地注册的 Python 纯函数节点。
- **产出**：流程可读写外部业务接口与数据库。

### Day 8：`agent` 自主循环节点（LangGraph 里嵌套 Pydantic AI Agent）
- **目标**：让单个节点成为具备自主工具调用循环的子 Agent（带最大步数限制与超时保护）。
- **产出**：复杂排查节点可自主多次查资料后再交回状态机。

### Day 9：循环与反思模式（Loop & Critic-Revise）
- **目标**：在 YAML 中配置条件回环（如“质量评分 < 80 则打回重写，最多 3 次”），防止死循环。
- **产出**：跑通“生成 → 审查打分 → 自动修订”闭环工作流。

### Day 10：子流程复用（Subgraph 嵌套）
- **目标**：支持一个 YAML 流程引用另一个独立 YAML 作为子图节点，实现业务积木化复用。
- **产出**：拆出通用的 `content_safety_check.yaml` 子流程并复用。

### Day 11：重试、超时与模型降级（RetryPolicy & FallbackModel）
- **目标**：为节点增加重试策略、超时控制和主备模型自动降级。
- **产出**：模拟主模型故障时自动切换备选模型并记录告警。

---

## Phase 3：企业级持久化、审批流与协议生态（Day 12 – Day 16）

### Day 12：SQLite Checkpointer 与断点续跑
- **目标**：接入 LangGraph Checkpointer，按 `thread_id` 持久化每步状态，支持进程重启后恢复执行。
- **产出**：`flow-lab runs` 查看历史执行记录与状态快照。

### Day 13：Human-in-the-Loop 人工审批节点（`interrupt` & `Command(resume=...)`）
- **目标**：实现 `human_approval` 节点，执行到此处自动挂起，等待人工批准/驳回/修改参数后继续流转。
- **产出**：`flow-lab resume <thread_id> --approve` 完整审批流演示。

### Day 14：并行分支与结果汇聚（Fan-Out / Fan-In）
- **目标**：支持在 YAML 中声明并行执行的多个分析节点（如并发查法务/财务/技术风险），最后汇总节点合并结果。
- **产出**：多路并发显著缩短长流程端到端耗时。

### Day 15：在 `agent` 节点中接入 MCP（Model Context Protocol）
- **目标**：在 YAML 中为特定节点挂载 MCP Server，让业务节点无缝调用外部 MCP 工具生态。
- **产出**：成功在工作流节点内调用外部 MCP 工具。

### Day 16：技能注入（`SKILL.md`）与版本化 Prompt 管理
- **目标**：支持节点通过 `skill: code-review` 引用外部 `SKILL.md` 和独立 Prompt 模板文件，便于团队协作维护。
- **产出**：业务 Prompt 与流程拓扑彻底分离。

---

## Phase 4：可视化、评测与生产级上线（Day 17 – Day 21）

### Day 17：FastAPI + SSE 流式执行接口
- **目标**：封装 REST API（提交流程、查询状态、审批恢复）与 SSE 实时推送每个节点的开始/输出/完成事件。
- **产出**：后端引擎具备标准服务化接入能力。

### Day 18：极简可视化流程图 & 实时高亮监控页
- **目标**：用轻量前端（Mermaid / Cytoscape）自动把 YAML 渲染成流程图，并在执行时实时高亮当前节点与审批弹窗。
- **产出**：打开浏览器即可直观演示动态工作流执行过程。

### Day 19：工作流自动化评测（Eval）与回归基线
- **目标**：针对完整 YAML 流程编写测试用例集（输入 → 期望路径 + 期望结构化输出），配合 `TestModel` 与真实模型双轨验证。
- **产出**：一键输出路径命中率、输出准确率与总成本报告。

### Day 20：OpenTelemetry（OTel）全链路追踪与费用统计
- **目标**：串联 LangGraph 节点 Span 与 Pydantic AI LLM Span，统计每个节点的耗时与 `genai-prices` 成本占比。
- **产出**：清晰定位整条业务流程的瓶颈节点与成本大户。

### Day 21：配置热重载、CI 流水线与 `v1.0.0` 发布
- **目标**：完善 CLI + Web 服务打包、编写实战案例库（客服工单 / 代码审查 / 内容审核 3 套 YAML）、发布 `v1.0.0`。
- **产出**：一套真正可用于企业业务落地的动态 AI 工作流引擎。

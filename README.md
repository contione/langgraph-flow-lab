# 🔀 LangGraph Flow Lab

> **21 天深度实战计划**：构建一套 **YAML / JSON 声明式动态流程配置 → LangGraph `StateGraph` 状态机编译器 → Pydantic AI 强类型节点执行器** 的企业级 AI 业务工作流引擎（`flow-lab`）。

🌐 **交互式学习路线 & 打卡看板（GitHub Pages）**：https://contione.github.io/langgraph-flow-lab/

---

## 💡 为什么是这个架构？

```text
YAML / JSON 流程配置 (DSL)
        │  Pydantic Schema 校验
        ▼
GraphCompiler (动态图编译器)
        │  add_node / add_edge / add_conditional_edges
        ▼
LangGraph StateGraph (外层确定性状态机)
   ├── Checkpointer (SQLite 断点持久化 & 故障恢复)
   ├── Human-in-the-Loop (interrupt 人工审批挂起/继续)
   └── 5 种原子节点 (节点内由 Pydantic AI 执行)
        ├── llm            (单步强类型结构化推理)
        ├── agent          (带工具 / MCP / Skills 的自主子 Agent)
        ├── router         (安全规则 / LLM 枚举条件分支)
        ├── tool / http    (确定性代码与外部 API 调用)
        └── human_approval (人工审批确认节点)
```

- **业务改流程不用改代码**：新增审核节点、调整路由规则、切换模型，直接改 YAML/JSON 配置即可生效。
- **一鱼两吃**：同时精通 **LangGraph**（状态机、持久化、审批流、时间旅行）与 **Pydantic AI**（多模型路由、强类型结构化输出、MCP、Eval、OTel）。

---

## 📅 21 天迭代总览

详细每日计划见 [LEARNING_PLAN.md](LEARNING_PLAN.md) 或访问 [GitHub Pages 交互看板](https://contione.github.io/langgraph-flow-lab/)。

| 阶段 | 天数 | 主题 | 核心产出 |
| :--- | :--- | :--- | :--- |
| **Phase 1：DSL 与动态编译** | Day 1 – Day 5 | 流程 Schema + 动态编译 LangGraph | YAML 校验、图编译器、5 类节点骨架、变量模板 |
| **Phase 2：Pydantic AI 节点** | Day 6 – Day 11 | 多模型、结构化输出、条件路由与工具 | LLM 节点、安全 Router、HTTP/Python 节点、Agent 节点 |
| **Phase 3：企业级核心能力** | Day 12 – Day 16 | 持久化、人工审批、并发、MCP 与 Skills | SQLite Checkpointer、HITL 审批恢复、并行分支、MCP |
| **Phase 4：可视化与生产化** | Day 17 – Day 21 | FastAPI SSE、可视化画布、Eval、OTel | 实时执行高亮前端、热重载、自动化评测与链路追踪 |

---

## 📄 示例业务流程（`workflows/demo_approval.yaml`）

见 [workflows/demo_approval.yaml](workflows/demo_approval.yaml)：一条完整的「工单意图分类 → 风险条件路由 → Agent 自动处理 / 人工审批 → 汇总回复」动态配置示例。

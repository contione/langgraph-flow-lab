# Day 1：流程 DSL 设计（Pydantic Schema）与 YAML 加载器

## 1. 本日目标与具体实现

### 本日目标
- 定义声明式工作流 DSL 的强类型 Pydantic v2 Schema：`WorkflowSpec`、`NodeSpec`（可辨识联合类型）、`EdgeSpec`。
- 实现 YAML / JSON 加载器与全链路图拓扑合法性校验，在编译到 LangGraph 之前提前拦截配置错误：
  - 非法节点类型与拼写错误字段（`extra="forbid"`）
  - 保留节点名（`START`/`END`）与非法节点 ID
  - 缺失入口节点（`entry`）
  - 悬空边引用、重复边、错误使用 `from: START`
  - 控制流节点（`router` / `human_approval`）内部目标悬空或与静态 `edges` 冲突
  - 死胡同节点（无出边）、不可达孤立节点、以及无法到达 `END` 的纯死循环
- 提供 `flow-lab validate <file>` CLI 命令，以表格形式展示工作流节点与流转关系。

### 具体产出
- 完整的 `flow_lab.dsl` 包（Schema + Loader + 自定义异常体系）
- `flow-lab validate workflows/demo_approval.yaml` 命令可正常校验并输出结构化拓扑表
- 19 个单元测试覆盖正常场景、JSON/YAML 双格式、合法回环与各类非法配置

---

## 2. 新增 / 修改文件清单与关键代码说明

| 文件 | 变更 | 职责说明 |
|---|---|---|
| `src/flow_lab/dsl/__init__.py` | 新增 | 统一导出 DSL Schema 模型、加载函数与异常类 |
| `src/flow_lab/dsl/schema.py` | 新增 | 定义 `WorkflowSpec`、6 种节点 Spec（`NodeSpec` 辨识联合）、`EdgeSpec` 及图完整性 `@model_validator` |
| `src/flow_lab/dsl/loader.py` | 新增 | 提供 `load_workflow` / `load_workflow_from_str` / `load_workflow_from_dict` 与人类可读错误格式化 |
| `src/flow_lab/cli.py` | 修改 | 新增 `flow-lab validate <workflow_file>` 命令，更新 `flow-lab status` 为 Day 1 |
| `tests/test_dsl.py` | 新增 | 15 个 DSL Schema 与加载器单元测试（覆盖正常图、合法循环与 10+ 种非法拓扑） |
| `tests/test_cli.py` | 新增 | 4 个 CLI 测试（`status`、合法/非法/缺失文件的 `validate` 行为与退出码） |
| `docs/days/day-01.md` | 新增 | Day 1 迭代总结与设计文档 |

### 关键代码片段

1. **可辨识联合（Discriminated Union）建模多态节点**（`src/flow_lab/dsl/schema.py`）：
```python
NodeSpec = Annotated[
    LlmNodeSpec
    | AgentNodeSpec
    | RouterNodeSpec
    | HumanApprovalNodeSpec
    | HttpNodeSpec
    | PythonNodeSpec,
    Field(discriminator="type"),
]
```
通过 `discriminator="type"`，Pydantic v2 会先根据 `type` 字段路由到对应的节点模型再校验字段，既能 O(1) 精准定位错误字段，又能直接拒绝未注册的非法节点类型。

2. **统一出边提取与图连通性 BFS 校验**（`src/flow_lab/dsl/schema.py`）：
- `WorkflowSpec.outgoing_targets(node_id)` 将静态 `edges` 与 `router`（`cases` + `default`）、`human_approval`（`on_approve` + `on_reject`）的隐式跳转统一为图邻接表。
- `_validate_graph_integrity` 基于邻接表从 `entry` 做一次 BFS，同时验证：所有节点均可达（无孤立节点）、每个节点均有出边（无死胡同）、且至少存在一条从 `entry` 到达 `END` 的终止路径（允许带退出条件的合法循环，为 Day 9 的 Critic-Revise 预留能力）。

3. **YAML `from` 保留字别名映射**（`src/flow_lab/dsl/schema.py`）：
```python
class EdgeSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    source: str = Field(alias="from", min_length=1)
    target: str = Field(alias="to", min_length=1)
```
YAML 中可以自然书写 `from: classify` / `to: route_by_risk`，Python 代码中则使用合法属性名 `edge.source` / `edge.target`。

---

## 3. 核心概念与 LangGraph / Pydantic AI 设计解析

- **为什么在编译到 LangGraph 之前需要强类型 DSL 校验层？**
  LangGraph 的 `StateGraph` 是基于 Python 代码动态构建的，如果在运行期才发现某条 `add_conditional_edges` 指向了不存在的节点名，或某个 YAML 字段拼写错误（例如把 `prompt` 写成 `promtp`），排查成本极高。在最外层引入 Pydantic v2 严格 Schema（`extra="forbid"`）和静态图检查，可以把配置类 Bug 100% 拦截在 `validate` 阶段。
- **静态边 vs. 控制流节点的显式分离**
  在 LangGraph 中，普通节点通过 `add_edge(src, dst)` 连接，而路由与人工审批节点通过 `add_conditional_edges` 或 `Command(goto=...)` 决定下一跳。因此 Day 1 明确禁止对 `router` / `human_approval` 再额外挂静态出边，保证 YAML 语义与未来 Day 3 `GraphCompiler` 的编译规则一一对应。
- **面向 Pydantic AI 节点执行器的字段预留**
  `LlmNodeSpec` 与 `AgentNodeSpec` 已预留 `model`、`output_schema`、`temperature`、`max_tokens`、`base_url`、`api_key_env` 等字段，后续 Day 4（多模型工厂）与 Day 5（结构化输出）可直接消费而无需破坏 YAML 兼容性。

---

## 4. 单元测试与 `deepseek-v4-flash` 实测结果

### 质量门禁与单元测试
- `uv run ruff check .`：`All checks passed!`（0 errors / 0 warnings）
- `uv run pytest -v`：`19 passed in 0.36s`

### CLI 校验实测
运行 `uv run flow-lab validate workflows/demo_approval.yaml` 输出：

```text
              Workflow: ticket-triage-and-approval (v1.0)
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Node ID          ┃ Type           ┃ Transitions                      ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ classify (entry) │ llm            │ → route_by_risk                  │
│ route_by_risk    │ router         │ → manager_approval, auto_resolve │
│ manager_approval │ human_approval │ → auto_resolve, reject_reply     │
│ auto_resolve     │ agent          │ → END                            │
│ reject_reply     │ llm            │ → END                            │
└──────────────────┴────────────────┴──────────────────────────────────┘
✓ Valid workflow: 5 nodes, 3 static edges, entry=classify
```

### `deepseek-v4-flash` 实测说明
- 本日（Day 1）聚焦离线 DSL Schema 定义与静态 YAML/JSON 图校验，不涉及模型网络调用；`workflows/demo_approval.yaml` 中已配置默认模型 `deepseek:deepseek-v4-flash`，并通过了全部 Schema 校验。
- 真实 `deepseek-v4-flash` 联调实测将在 **Day 4（多模型工厂）** 与 **Day 5（`llm` 原子节点结构化输出）** 接入并记录完整调用结果。

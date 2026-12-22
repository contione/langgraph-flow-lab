"""Strongly-typed Pydantic v2 DSL schema for flow-lab workflows."""

from __future__ import annotations

import re
from collections import deque
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

START_NODE = "START"
END_NODE = "END"
RESERVED_NODE_IDS = frozenset({START_NODE, END_NODE})
NODE_ID_PATTERN = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_-]*$")


class _StrictModel(BaseModel):
    """Base model that rejects unknown fields to catch typos in YAML/JSON."""

    model_config = ConfigDict(extra="forbid")


class LlmNodeSpec(_StrictModel):
    """Single-turn LLM call node with optional structured output schema."""

    type: Literal["llm"]
    model: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    system_prompt: str | None = None
    output_schema: dict[str, str] | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, gt=0)
    base_url: str | None = None
    api_key_env: str | None = None


class AgentNodeSpec(_StrictModel):
    """Autonomous Pydantic AI agent node with tool-calling loop."""

    type: Literal["agent"]
    model: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    instructions: str | None = None
    output_schema: dict[str, str] | None = None
    tools: list[str] = Field(default_factory=list)
    max_steps: int = Field(default=10, gt=0)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, gt=0)
    base_url: str | None = None
    api_key_env: str | None = None


class RouterCase(_StrictModel):
    """Single conditional branch inside a router node."""

    when: str = Field(min_length=1)
    target: str = Field(min_length=1)


class RouterNodeSpec(_StrictModel):
    """Conditional routing node evaluated safely without bare eval."""

    type: Literal["router"]
    cases: list[RouterCase] = Field(min_length=1)
    default: str = Field(min_length=1)


class HumanApprovalNodeSpec(_StrictModel):
    """Human-in-the-loop interrupt node for approval workflows."""

    type: Literal["human_approval"]
    message: str = Field(min_length=1)
    on_approve: str = Field(min_length=1)
    on_reject: str = Field(min_length=1)


class HttpNodeSpec(_StrictModel):
    """Deterministic HTTP request node for external API / webhook calls."""

    type: Literal["http"]
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    url: str = Field(min_length=1)
    headers: dict[str, str] = Field(default_factory=dict)
    body: dict[str, Any] | str | None = None
    timeout_seconds: float = Field(default=30.0, gt=0)


class PythonNodeSpec(_StrictModel):
    """Deterministic local Python callable node."""

    type: Literal["python"]
    handler: str = Field(min_length=1)
    args: dict[str, Any] = Field(default_factory=dict)


NodeSpec = Annotated[
    LlmNodeSpec
    | AgentNodeSpec
    | RouterNodeSpec
    | HumanApprovalNodeSpec
    | HttpNodeSpec
    | PythonNodeSpec,
    Field(discriminator="type"),
]


class EdgeSpec(BaseModel):
    """Directed static edge between two workflow nodes (or to END)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    source: str = Field(alias="from", min_length=1)
    target: str = Field(alias="to", min_length=1)


class WorkflowSpec(_StrictModel):
    """Top-level declarative workflow specification."""

    name: str = Field(min_length=1)
    version: str = Field(default="1.0", min_length=1)
    description: str = ""
    entry: str = Field(min_length=1)
    nodes: dict[str, NodeSpec] = Field(min_length=1)
    edges: list[EdgeSpec] = Field(default_factory=list)

    def outgoing_targets(self, node_id: str) -> list[str]:
        """Return all outgoing target IDs (including END) for a node."""
        node = self.nodes[node_id]
        targets: list[str] = []

        if isinstance(node, RouterNodeSpec):
            targets.extend(case.target for case in node.cases)
            targets.append(node.default)
        elif isinstance(node, HumanApprovalNodeSpec):
            targets.extend([node.on_approve, node.on_reject])

        targets.extend(edge.target for edge in self.edges if edge.source == node_id)
        return targets

    @model_validator(mode="after")
    def _validate_graph_integrity(self) -> WorkflowSpec:
        errors: list[str] = []
        node_ids = set(self.nodes.keys())

        # 1. Validate node IDs (no reserved names, valid identifier characters)
        for node_id in self.nodes:
            if node_id in RESERVED_NODE_IDS:
                errors.append(f"Node ID '{node_id}' is reserved and cannot be used.")
            elif not NODE_ID_PATTERN.match(node_id):
                errors.append(
                    f"Node ID '{node_id}' is invalid; must match '{NODE_ID_PATTERN.pattern}'."
                )

        # 2. Validate entry node exists
        if self.entry not in node_ids:
            errors.append(f"Entry node '{self.entry}' is not defined in 'nodes'.")

        # 3. Validate static edges (dangling refs, duplicates, conflicts with control nodes)
        seen_edges: set[tuple[str, str]] = set()
        for idx, edge in enumerate(self.edges):
            if edge.source == START_NODE:
                errors.append(
                    f"Edge #{idx + 1} uses '{START_NODE}' as 'from'; "
                    "specify the starting node via top-level 'entry' instead."
                )
            elif edge.source not in node_ids:
                errors.append(
                    f"Edge #{idx + 1} references unknown source node '{edge.source}'."
                )
            else:
                src_node = self.nodes[edge.source]
                if isinstance(src_node, (RouterNodeSpec, HumanApprovalNodeSpec)):
                    errors.append(
                        f"Edge #{idx + 1} defines a static edge from {src_node.type} node "
                        f"'{edge.source}'; define outgoing targets on the node itself."
                    )

            if edge.target == START_NODE:
                errors.append(f"Edge #{idx + 1} cannot point to '{START_NODE}'.")
            elif edge.target != END_NODE and edge.target not in node_ids:
                errors.append(
                    f"Edge #{idx + 1} references unknown target node '{edge.target}'."
                )

            pair = (edge.source, edge.target)
            if pair in seen_edges:
                errors.append(f"Duplicate edge from '{edge.source}' to '{edge.target}'.")
            seen_edges.add(pair)

        # 4. Validate targets inside router and human_approval nodes
        for node_id, node in self.nodes.items():
            if isinstance(node, RouterNodeSpec):
                for case_idx, case in enumerate(node.cases):
                    if case.target != END_NODE and case.target not in node_ids:
                        errors.append(
                            f"Router node '{node_id}' case #{case_idx + 1} references "
                            f"unknown target '{case.target}'."
                        )
                if node.default != END_NODE and node.default not in node_ids:
                    errors.append(
                        f"Router node '{node_id}' default references "
                        f"unknown target '{node.default}'."
                    )
            elif isinstance(node, HumanApprovalNodeSpec):
                if node.on_approve != END_NODE and node.on_approve not in node_ids:
                    errors.append(
                        f"Human approval node '{node_id}' on_approve references "
                        f"unknown target '{node.on_approve}'."
                    )
                if node.on_reject != END_NODE and node.on_reject not in node_ids:
                    errors.append(
                        f"Human approval node '{node_id}' on_reject references "
                        f"unknown target '{node.on_reject}'."
                    )

        if errors:
            raise ValueError("; ".join(errors))

        # 5. Validate dead-end nodes, reachability from entry, and path to END
        for node_id in self.nodes:
            if not self.outgoing_targets(node_id):
                errors.append(
                    f"Node '{node_id}' has no outgoing transition "
                    f"(add an edge to another node or '{END_NODE}')."
                )

        visited: set[str] = set()
        reaches_end = False
        queue: deque[str] = deque([self.entry])
        while queue:
            current = queue.popleft()
            if current in visited:
                continue
            visited.add(current)
            for target in self.outgoing_targets(current):
                if target == END_NODE:
                    reaches_end = True
                elif target not in visited and target in node_ids:
                    queue.append(target)

        unreachable = sorted(node_ids - visited)
        if unreachable:
            errors.append(
                f"Unreachable node(s) from entry '{self.entry}': {', '.join(unreachable)}."
            )

        if not reaches_end:
            errors.append(
                f"Workflow has no reachable path from entry '{self.entry}' to '{END_NODE}'."
            )

        if errors:
            raise ValueError("; ".join(errors))

        return self

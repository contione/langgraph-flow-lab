"""Unit tests for the Day 1 workflow DSL schema and YAML/JSON loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from flow_lab.dsl import (
    AgentNodeSpec,
    HttpNodeSpec,
    HumanApprovalNodeSpec,
    LlmNodeSpec,
    PythonNodeSpec,
    RouterNodeSpec,
    WorkflowFileNotFoundError,
    WorkflowParseError,
    WorkflowValidationError,
    load_workflow,
    load_workflow_from_dict,
    load_workflow_from_str,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_YAML = REPO_ROOT / "workflows" / "demo_approval.yaml"


def _minimal_workflow(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "name": "minimal-flow",
        "entry": "step1",
        "nodes": {
            "step1": {
                "type": "llm",
                "model": "deepseek:deepseek-v4-flash",
                "prompt": "Hello {{ inputs.user }}",
            }
        },
        "edges": [{"from": "step1", "to": "END"}],
    }
    base.update(overrides)
    return base


def test_load_demo_approval_yaml() -> None:
    spec = load_workflow(DEMO_YAML)

    assert spec.name == "ticket-triage-and-approval"
    assert spec.version == "1.0"
    assert spec.entry == "classify"
    assert len(spec.nodes) == 5
    assert len(spec.edges) == 3

    assert isinstance(spec.nodes["classify"], LlmNodeSpec)
    assert spec.nodes["classify"].output_schema == {
        "category": "string",
        "risk_level": "low | high",
        "summary": "string",
    }
    assert isinstance(spec.nodes["route_by_risk"], RouterNodeSpec)
    assert isinstance(spec.nodes["manager_approval"], HumanApprovalNodeSpec)
    assert isinstance(spec.nodes["auto_resolve"], AgentNodeSpec)
    assert isinstance(spec.nodes["reject_reply"], LlmNodeSpec)

    assert spec.outgoing_targets("classify") == ["route_by_risk"]
    assert spec.outgoing_targets("route_by_risk") == ["manager_approval", "auto_resolve"]
    assert spec.outgoing_targets("manager_approval") == ["auto_resolve", "reject_reply"]
    assert spec.outgoing_targets("auto_resolve") == ["END"]
    assert spec.outgoing_targets("reject_reply") == ["END"]


def test_load_all_node_types_and_json_format(tmp_path: Path) -> None:
    payload = {
        "name": "all-node-types",
        "version": "2.0",
        "entry": "fetch",
        "nodes": {
            "fetch": {
                "type": "http",
                "method": "POST",
                "url": "https://api.example.com/tickets",
                "headers": {"X-Env": "test"},
                "body": {"id": "{{ inputs.id }}"},
            },
            "transform": {
                "type": "python",
                "handler": "my_pkg.clean_ticket",
                "args": {"strip": True},
            },
            "summarize": {
                "type": "llm",
                "model": "deepseek:deepseek-v4-flash",
                "prompt": "Summarize: {{ vars.transform }}",
                "temperature": 0.2,
                "max_tokens": 512,
            },
        },
        "edges": [
            {"from": "fetch", "to": "transform"},
            {"from": "transform", "to": "summarize"},
            {"from": "summarize", "to": "END"},
        ],
    }

    json_file = tmp_path / "workflow.json"
    json_file.write_text(json.dumps(payload), encoding="utf-8")

    spec = load_workflow(json_file)
    assert isinstance(spec.nodes["fetch"], HttpNodeSpec)
    assert isinstance(spec.nodes["transform"], PythonNodeSpec)
    assert isinstance(spec.nodes["summarize"], LlmNodeSpec)
    assert spec.nodes["summarize"].temperature == 0.2


def test_valid_critic_revise_cycle_with_exit() -> None:
    data = {
        "name": "critic-revise",
        "entry": "draft",
        "nodes": {
            "draft": {
                "type": "llm",
                "model": "deepseek:deepseek-v4-flash",
                "prompt": "Write draft",
            },
            "critic": {
                "type": "router",
                "cases": [{"when": "vars.draft.score < 80", "target": "draft"}],
                "default": "END",
            },
        },
        "edges": [{"from": "draft", "to": "critic"}],
    }
    spec = load_workflow_from_dict(data)
    assert spec.outgoing_targets("critic") == ["draft", "END"]


def test_rejects_unknown_node_type() -> None:
    data = _minimal_workflow(
        nodes={
            "step1": {
                "type": "magic_ai",
                "prompt": "nope",
            }
        }
    )
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(data)
    assert "magic_ai" in str(exc_info.value)


def test_rejects_unknown_extra_field() -> None:
    data = _minimal_workflow(unknown_top_field=123)
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(data)
    assert "unknown_top_field" in str(exc_info.value)


def test_rejects_reserved_and_invalid_node_ids() -> None:
    reserved = _minimal_workflow(
        entry="END",
        nodes={
            "END": {
                "type": "llm",
                "model": "deepseek:deepseek-v4-flash",
                "prompt": "hi",
            }
        },
        edges=[{"from": "END", "to": "END"}],
    )
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(reserved)
    assert "reserved" in str(exc_info.value)

    bad_id = _minimal_workflow(
        entry="bad node",
        nodes={
            "bad node": {
                "type": "llm",
                "model": "deepseek:deepseek-v4-flash",
                "prompt": "hi",
            }
        },
        edges=[{"from": "bad node", "to": "END"}],
    )
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(bad_id)
    assert "invalid" in str(exc_info.value)


def test_rejects_missing_entry_node() -> None:
    data = _minimal_workflow(entry="nonexistent")
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(data)
    assert "Entry node 'nonexistent'" in str(exc_info.value)


def test_rejects_dangling_edge_references() -> None:
    data = _minimal_workflow(
        edges=[
            {"from": "step1", "to": "ghost_node"},
            {"from": "step1", "to": "END"},
        ]
    )
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(data)
    assert "unknown target node 'ghost_node'" in str(exc_info.value)


def test_rejects_start_in_edges() -> None:
    data = _minimal_workflow(
        edges=[
            {"from": "START", "to": "step1"},
            {"from": "step1", "to": "END"},
        ]
    )
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(data)
    assert "START" in str(exc_info.value)


def test_rejects_duplicate_edges() -> None:
    data = _minimal_workflow(
        edges=[
            {"from": "step1", "to": "END"},
            {"from": "step1", "to": "END"},
        ]
    )
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(data)
    assert "Duplicate edge" in str(exc_info.value)


def test_rejects_static_edge_from_router() -> None:
    data = {
        "name": "bad-router-edge",
        "entry": "r1",
        "nodes": {
            "r1": {
                "type": "router",
                "cases": [{"when": "True", "target": "END"}],
                "default": "END",
            }
        },
        "edges": [{"from": "r1", "to": "END"}],
    }
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(data)
    assert "static edge from router node" in str(exc_info.value)


def test_rejects_dangling_router_and_approval_targets() -> None:
    bad_router = {
        "name": "bad-router",
        "entry": "r1",
        "nodes": {
            "r1": {
                "type": "router",
                "cases": [{"when": "a == 1", "target": "missing_target"}],
                "default": "END",
            }
        },
    }
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(bad_router)
    assert "missing_target" in str(exc_info.value)

    bad_approval = {
        "name": "bad-approval",
        "entry": "a1",
        "nodes": {
            "a1": {
                "type": "human_approval",
                "message": "Approve?",
                "on_approve": "END",
                "on_reject": "missing_reject",
            }
        },
    }
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(bad_approval)
    assert "missing_reject" in str(exc_info.value)


def test_rejects_dead_end_and_unreachable_nodes() -> None:
    dead_end = _minimal_workflow(edges=[])
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(dead_end)
    assert "no outgoing transition" in str(exc_info.value)

    orphan = _minimal_workflow(
        nodes={
            "step1": {
                "type": "llm",
                "model": "deepseek:deepseek-v4-flash",
                "prompt": "hi",
            },
            "orphan": {
                "type": "llm",
                "model": "deepseek:deepseek-v4-flash",
                "prompt": "never reached",
            },
        },
        edges=[
            {"from": "step1", "to": "END"},
            {"from": "orphan", "to": "END"},
        ],
    )
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(orphan)
    assert "Unreachable node(s)" in str(exc_info.value)
    assert "orphan" in str(exc_info.value)


def test_rejects_infinite_cycle_with_no_end() -> None:
    cycle = {
        "name": "infinite-loop",
        "entry": "a",
        "nodes": {
            "a": {"type": "python", "handler": "fn_a"},
            "b": {"type": "python", "handler": "fn_b"},
        },
        "edges": [
            {"from": "a", "to": "b"},
            {"from": "b", "to": "a"},
        ],
    }
    with pytest.raises(WorkflowValidationError) as exc_info:
        load_workflow_from_dict(cycle)
    assert "no reachable path" in str(exc_info.value)


def test_file_not_found_and_parse_errors(tmp_path: Path) -> None:
    with pytest.raises(WorkflowFileNotFoundError):
        load_workflow(tmp_path / "does_not_exist.yaml")

    with pytest.raises(WorkflowParseError):
        load_workflow_from_str(":::invalid: [yaml", fmt="yaml")

    with pytest.raises(WorkflowParseError):
        load_workflow_from_str("- just\n- a\n- list\n", fmt="yaml")

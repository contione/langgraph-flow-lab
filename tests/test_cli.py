"""Unit tests for the flow-lab CLI commands."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from flow_lab.cli import app

runner = CliRunner()
REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_YAML = REPO_ROOT / "workflows" / "demo_approval.yaml"


def test_cli_status() -> None:
    result = runner.invoke(app, ["status"])
    assert result.exit_code == 0
    assert "Day 1" in result.stdout


def test_cli_validate_demo_yaml() -> None:
    result = runner.invoke(app, ["validate", str(DEMO_YAML)])
    assert result.exit_code == 0
    assert "ticket-triage-and-approval" in result.stdout
    assert "Valid workflow" in result.stdout
    assert "classify" in result.stdout


def test_cli_validate_invalid_yaml(tmp_path: Path) -> None:
    bad_file = tmp_path / "invalid.yaml"
    bad_file.write_text(
        "name: broken\nentry: missing\nnodes:\n  a:\n    type: llm\n    model: m\n    prompt: p\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["validate", str(bad_file)])
    assert result.exit_code == 1


def test_cli_validate_missing_file(tmp_path: Path) -> None:
    result = runner.invoke(app, ["validate", str(tmp_path / "nope.yaml")])
    assert result.exit_code == 1

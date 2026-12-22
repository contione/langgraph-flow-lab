"""YAML/JSON workflow loader with structured error reporting."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import ValidationError

from flow_lab.dsl.schema import WorkflowSpec


class WorkflowLoadError(Exception):
    """Base error raised when a workflow file cannot be loaded or validated."""

    def __init__(
        self,
        message: str,
        *,
        path: Path | None = None,
        errors: list[str] | None = None,
    ) -> None:
        super().__init__(message)
        self.path = path
        self.errors = errors or [message]


class WorkflowFileNotFoundError(WorkflowLoadError):
    """Raised when the specified workflow file does not exist."""


class WorkflowParseError(WorkflowLoadError):
    """Raised when YAML or JSON parsing fails or root structure is invalid."""


class WorkflowValidationError(WorkflowLoadError):
    """Raised when parsed workflow data violates WorkflowSpec schema or graph rules."""


def _format_pydantic_errors(exc: ValidationError) -> list[str]:
    formatted: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err["loc"]) if err["loc"] else "<root>"
        msg = err["msg"]
        # Pydantic prefixes model_validator ValueError messages with "Value error, "
        if msg.startswith("Value error, "):
            msg = msg.removeprefix("Value error, ")
        formatted.append(f"{loc}: {msg}")
    return formatted


def load_workflow_from_dict(
    data: Any,
    *,
    path: Path | None = None,
) -> WorkflowSpec:
    """Validate an already-parsed mapping into a WorkflowSpec."""
    if not isinstance(data, dict):
        raise WorkflowParseError(
            "Workflow document root must be a YAML/JSON mapping (object).",
            path=path,
        )

    try:
        return WorkflowSpec.model_validate(data)
    except ValidationError as exc:
        errors = _format_pydantic_errors(exc)
        summary = f"Workflow validation failed with {len(errors)} error(s):\n" + "\n".join(
            f"  - {e}" for e in errors
        )
        raise WorkflowValidationError(summary, path=path, errors=errors) from exc


def load_workflow_from_str(
    content: str,
    *,
    fmt: Literal["yaml", "json"] = "yaml",
    path: Path | None = None,
) -> WorkflowSpec:
    """Parse YAML or JSON text and validate it into a WorkflowSpec."""
    try:
        if fmt == "json":
            raw = json.loads(content)
        else:
            raw = yaml.safe_load(content)
    except (yaml.YAMLError, json.JSONDecodeError) as exc:
        raise WorkflowParseError(
            f"Failed to parse {fmt.upper()} content: {exc}",
            path=path,
        ) from exc

    return load_workflow_from_dict(raw, path=path)


def load_workflow(path: str | Path) -> WorkflowSpec:
    """Load and validate a workflow definition from a YAML or JSON file."""
    file_path = Path(path)
    if not file_path.exists():
        raise WorkflowFileNotFoundError(
            f"Workflow file not found: {file_path}",
            path=file_path,
        )
    if not file_path.is_file():
        raise WorkflowFileNotFoundError(
            f"Workflow path is not a file: {file_path}",
            path=file_path,
        )

    suffix = file_path.suffix.lower()
    fmt: Literal["yaml", "json"] = "json" if suffix == ".json" else "yaml"
    content = file_path.read_text(encoding="utf-8")
    return load_workflow_from_str(content, fmt=fmt, path=file_path)

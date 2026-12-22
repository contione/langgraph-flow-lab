"""CLI entrypoint for flow-lab (evolves over 21 daily iterations)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from flow_lab import __version__
from flow_lab.dsl import WorkflowLoadError, load_workflow

app = typer.Typer(
    name="flow-lab",
    help="Dynamic YAML/JSON workflow engine powered by LangGraph + Pydantic AI.",
    no_args_is_help=True,
)
console = Console()
err_console = Console(stderr=True)


@app.command()
def status() -> None:
    """Show current build stage and next milestone."""
    console.print(
        Panel.fit(
            f"[bold cyan]flow-lab[/bold cyan] v{__version__}\n"
            "Stage: [bold green]Day 1 — Workflow DSL Schema & YAML Validator[/bold green]\n"
            "Next : [yellow]Day 2 — Global State Model & Template Renderer[/yellow]\n"
            "Plan : https://contione.github.io/langgraph-flow-lab/",
            title="🔀 LangGraph Flow Lab",
            border_style="cyan",
        )
    )


@app.command()
def validate(
    workflow_file: Annotated[
        Path,
        typer.Argument(help="Path to the YAML or JSON workflow definition file."),
    ],
) -> None:
    """Validate a YAML/JSON workflow definition and print its structure."""
    try:
        spec = load_workflow(workflow_file)
    except WorkflowLoadError as exc:
        err_console.print(
            Panel(
                "\n".join(f"• {e}" for e in exc.errors),
                title=f"[bold red]Invalid Workflow: {workflow_file}[/bold red]",
                border_style="red",
            )
        )
        raise typer.Exit(code=1) from exc

    table = Table(title=f"Workflow: {spec.name} (v{spec.version})", border_style="green")
    table.add_column("Node ID", style="cyan", no_wrap=True)
    table.add_column("Type", style="magenta", no_wrap=True)
    table.add_column("Transitions", style="white")

    for node_id, node in spec.nodes.items():
        marker = " [bold green](entry)[/bold green]" if node_id == spec.entry else ""
        targets = ", ".join(spec.outgoing_targets(node_id))
        table.add_row(f"{node_id}{marker}", node.type, f"→ {targets}")

    console.print(table)
    console.print(
        f"[bold green]✓ Valid workflow[/bold green]: "
        f"{len(spec.nodes)} nodes, {len(spec.edges)} static edges, entry=[cyan]{spec.entry}[/cyan]"
    )


if __name__ == "__main__":
    app()


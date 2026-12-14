"""CLI entrypoint for flow-lab (evolves over 21 daily iterations)."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.panel import Panel

from flow_lab import __version__

app = typer.Typer(
    name="flow-lab",
    help="Dynamic YAML/JSON workflow engine powered by LangGraph + Pydantic AI.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def status() -> None:
    """Show current build stage and next milestone."""
    console.print(
        Panel.fit(
            f"[bold cyan]flow-lab[/bold cyan] v{__version__}\n"
            "Stage: [bold green]Day 0 — Project Initialized[/bold green]\n"
            "Next : [yellow]Day 1 — Workflow DSL Schema & YAML Validator[/yellow]\n"
            "Plan : https://contione.github.io/langgraph-flow-lab/",
            title="🔀 LangGraph Flow Lab",
            border_style="cyan",
        )
    )


if __name__ == "__main__":
    app()

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.prompt import Prompt as RichPrompt

from .cli import run_session
from . import config
from .config import GITHUB_TOKEN
from . import history as hist

app = typer.Typer(
    help="Craft high-quality LLM prompts interactively with GitHub Copilot.",
    add_completion=False,
)
console = Console()


@app.command()
def main(
    description: str = typer.Argument(
        default=None,
        help="Short description of what you want the prompt to do.",
    ),
    quick: bool = typer.Option(
        False,
        "--quick",
        "-q",
        help="Skip clarifying questions and finalize immediately.",
    ),
    rounds: int = typer.Option(
        2,
        "--rounds",
        "-r",
        min=1,
        max=5,
        help="Number of clarifying question rounds (default: 2).",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Save the final prompt to this file.",
        writable=True,
        resolve_path=True,
    ),
    token: Optional[str] = typer.Option(
        None,
        "--token",
        "-t",
        help="GitHub Personal Access Token (overrides GITHUB_TOKEN in .env).",
        hide_input=True,
    ),
) -> None:
    if token:
        config.GITHUB_TOKEN = token
        from . import llm
        llm._get_client.cache_clear()

    if not config.GITHUB_TOKEN:
        console.print("[bold red]Error:[/] GITHUB_TOKEN is not set.")
        console.print(
            "Set [cyan]GITHUB_TOKEN[/] in your [cyan].env[/] file, or pass it directly with [cyan]--token ghp_xxx[/]."
        )
        console.print(
            "Get a token at [link=https://github.com/settings/tokens]https://github.com/settings/tokens[/link]"
        )
        raise typer.Exit(1)

    if not description:
        description = RichPrompt.ask(
            "[bold]Describe what you want your prompt to do[/]"
        )

    if not description.strip():
        console.print("[red]Description cannot be empty.[/]")
        raise typer.Exit(1)

    run_session(description.strip(), quick=quick, rounds=rounds, output=output)


@app.command()
def web(
    host: str = typer.Option("127.0.0.1", "--host", help="Host to bind the server to."),
    port: int = typer.Option(8000, "--port", "-p", help="Port to listen on."),
    token: Optional[str] = typer.Option(
        None,
        "--token",
        "-t",
        help="GitHub Personal Access Token (overrides GITHUB_TOKEN in .env).",
        hide_input=True,
    ),
) -> None:
    """Launch the PromptHelper web interface."""
    if token:
        config.GITHUB_TOKEN = token
        from . import llm
        llm._get_client.cache_clear()

    if not config.GITHUB_TOKEN:
        console.print("[bold red]Error:[/] GITHUB_TOKEN is not set.")
        console.print(
            "Set [cyan]GITHUB_TOKEN[/] in your [cyan].env[/] file, or pass it directly with [cyan]--token ghp_xxx[/]."
        )
        raise typer.Exit(1)

    import uvicorn

    console.print(f"[bold green]✓[/] Starting PromptHelper web UI at [cyan]http://{host}:{port}[/]")
    uvicorn.run(
        "prompt_helper.web.app:app",
        host=host,
        port=port,
        reload=False,
    )


@app.command(name="history")
def history_cmd(
    show: Optional[int] = typer.Option(
        None,
        "--show",
        "-s",
        help="Print full details for history entry number N (1-based).",
    ),
    clear: bool = typer.Option(
        False,
        "--clear",
        help="Delete all saved prompt history.",
    ),
) -> None:
    """Browse previously created prompts."""
    if clear:
        confirm = typer.confirm("Delete all prompt history?", default=False)
        if confirm:
            from .history import HISTORY_FILE
            if HISTORY_FILE.exists():
                HISTORY_FILE.unlink()
            console.print("[bold green]✓ History cleared.[/]")
        else:
            console.print("[dim]Aborted.[/]")
        return

    entries = hist.load_entries()

    if not entries:
        console.print("[dim]No prompt history yet. Run a session to create your first entry.[/]")
        return

    if show is not None:
        idx = show - 1
        if idx < 0 or idx >= len(entries):
            console.print(f"[red]No entry #{show}. History has {len(entries)} item(s).[/]")
            raise typer.Exit(1)
        e = entries[idx]
        from rich.panel import Panel
        from rich.text import Text
        console.print(f"\n[bold]#{show}[/]  [dim]{e['created_at']}[/]  [cyan]{e['source']}[/]")
        console.print(f"[bold]Description:[/] {e['description']}\n")
        if e.get("qa_history"):
            console.print("[bold]Q&A:[/]")
            for qa in e["qa_history"]:
                console.print(f"  [cyan]Q:[/] {qa['question']}")
                console.print(f"  [dim]A:[/] {qa['answer']}")
            console.print()
        console.print(Panel(e["final"], title="[bold magenta]Final Prompt[/]", border_style="magenta"))
        return

    # List view
    from rich.table import Table
    table = Table(show_header=True, header_style="bold", box=None, pad_edge=False)
    table.add_column("#", style="dim", width=4)
    table.add_column("Date", style="dim", width=22)
    table.add_column("Source", width=6)
    table.add_column("Description", no_wrap=False)
    table.add_column("Preview", no_wrap=True, style="dim")

    for i, e in enumerate(entries, 1):
        date = e.get("created_at", "")[:19].replace("T", " ")
        source = e.get("source", "?")
        desc = e.get("description", "")[:60]
        preview = e.get("final", "").split("\n")[0][:60]
        table.add_row(str(i), date, source, desc, preview)

    console.print(table)
    console.print(f"\n[dim]Use --show N to view a full entry.[/]")


if __name__ == "__main__":
    try:
        app()
    except KeyboardInterrupt:
        console.print("\n[dim]Cancelled.[/]")

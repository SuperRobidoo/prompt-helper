from pathlib import Path

import pyperclip
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt as RichPrompt

from . import llm
from . import history as hist
from .llm import LLMError
from .prompt import Prompt

console = Console()


def run_session(
    description: str,
    *,
    quick: bool = False,
    rounds: int = 2,
    output: Path | None = None,
) -> None:
    state = Prompt(description=description)

    try:
        # Step 1: Generate draft
        with console.status("[bold blue]Generating draft prompt…[/]"):
            llm.draft_prompt(state)

        console.print(
            Panel(state.draft, title="[bold green]Draft Prompt[/]", border_style="green")
        )

        # Step 2: Clarifying question rounds (skipped in quick mode)
        if not quick:
            for round_num in range(1, rounds + 1):
                with console.status("[bold blue]Generating clarifying questions…[/]"):
                    questions = llm.ask_clarifying_questions(state)

                if not questions:
                    break

                console.print(f"\n[bold yellow]Round {round_num} — Clarifying Questions[/]")
                for i, question in enumerate(questions, 1):
                    console.print(f"  [cyan]{i}.[/] {question}")
                    answer = RichPrompt.ask("     [dim]Your answer[/]")
                    state.add_qa(question, answer)

                if round_num < rounds:
                    keep_going = RichPrompt.ask(
                        "\n[bold]Refine further?[/]",
                        choices=["y", "n"],
                        default="n",
                    )
                    if keep_going == "n":
                        break

        # Step 3: Finalize
        with console.status("[bold blue]Finalizing prompt…[/]"):
            llm.finalize_prompt(state)
        with console.status("[bold blue]Generating title…[/]"):
            try:
                title = llm.generate_title(state.final)
            except LLMError:
                title = ""
        hist.save_entry(state, "cli", name=title)

    except LLMError as exc:
        console.print(f"\n[bold red]Error:[/] {exc}")
        raise SystemExit(1)
    except KeyboardInterrupt:
        console.print("\n[dim]Cancelled.[/]")
        raise SystemExit(0)

    console.print(
        Panel(
            state.final,
            title="[bold magenta]✨ Final Prompt[/]",
            border_style="magenta",
        )
    )

    # Step 4: Save to file if requested
    if output:
        output.write_text(state.final, encoding="utf-8")
        console.print(f"\n[bold green]✓ Saved to {output}[/]")

    # Step 5: Copy to clipboard
    try:
        pyperclip.copy(state.final)
        console.print("[bold green]✓ Copied to clipboard![/]")
    except Exception:
        console.print(
            "\n[yellow]Could not copy to clipboard — here's the prompt to copy manually:[/]\n"
        )
        print(state.final)

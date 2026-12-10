"""CLI entry point: python app.py [--verbose] [--mode tools|snapshot]

--mode tools (default): interactive chat loop, Gemini + manual function calling.
--mode snapshot: prints every tool's raw output once and exits. No LLM, no API key
  needed -- useful to verify data collection independently of the LLM, or to demo
  the tool layer without burning API quota.
"""

import argparse
import json

from google import genai
from google.genai import types
from rich.console import Console
from rich.markdown import Markdown

import cache
import collectors
import config
import llm
import tools

console = Console()


def run_snapshot() -> None:
    console.print("[bold]Static facts[/bold] (collected once at startup)")
    console.print(cache.get())
    console.print()
    for name, fn in tools.FUNCTIONS.items():
        if name == "get_system_info":
            # The only tool that takes an argument -- calling it with none would
            # just show the "section required" validation error, which proves
            # nothing. Loop over every allowed section instead.
            for section in collectors.SYSTEM_INFO_SECTIONS:
                console.print(f"[bold]{name}(section={section!r})[/bold]")
                console.print(json.dumps(fn(section=section), indent=2, default=str))
                console.print()
            continue
        console.print(f"[bold]{name}[/bold]")
        console.print(json.dumps(fn(), indent=2, default=str))
        console.print()


def run_chat(verbose: bool) -> None:
    config.require_llm_config()
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    contents: list = []

    console.print("[bold]Mac hardware chatbot[/bold] -- ask about this Mac. Ctrl-D or 'exit' to quit.\n")
    while True:
        try:
            question = console.input("[bold cyan]> [/bold cyan]").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        if question.lower() in {"exit", "quit"}:
            break

        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=question)]))
        answer = llm.ask(client, contents, verbose=verbose)
        console.print(Markdown(answer))
        console.print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Hardware chatbot for this Mac")
    parser.add_argument("--verbose", action="store_true", help="log each tool call and its timing")
    parser.add_argument("--mode", choices=["tools", "snapshot"], default="tools")
    args = parser.parse_args()

    if args.mode == "snapshot":
        run_snapshot()
    else:
        run_chat(verbose=args.verbose)


if __name__ == "__main__":
    main()

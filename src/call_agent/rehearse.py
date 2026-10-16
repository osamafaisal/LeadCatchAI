"""Chat with the assistant in the terminal, as if you were a caller.

Usage:
    python -m call_agent.rehearse [--facts PATH] [--save]

Type what the caller says and press Enter.
    /end   finish the call and show the summary
    /quit  leave without a summary
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

import anthropic

from .agent import GREETING, Agent, AgentError, load_facts
from .extractor import ExtractionError, extract_lead
from .summary import format_summary

OUTPUT_DIR = Path("output")
MAX_CALLER_TURNS = 30
HELP = (
    "Type what the caller says and press Enter.\n"
    "  /end   finish the call and show the summary\n"
    "  /quit  leave without a summary"
)


def run_call(agent, extract=None, input_fn=input, print_fn=print, save=False) -> int:
    """Run one rehearsal call. Returns 0 on success, 1 if extraction failed."""
    extract = extract or extract_lead

    print_fn(HELP)
    print_fn("")
    print_fn(f"AI: {GREETING}")

    caller_turns = 0
    while True:
        try:
            line = input_fn("Caller: ")
        except (EOFError, KeyboardInterrupt):
            print_fn("\nLeaving without a summary.")
            return 0

        line = line.strip()
        if not line:
            continue
        if line == "/quit":
            print_fn("Leaving without a summary.")
            return 0
        if line == "/end":
            break
        if caller_turns >= MAX_CALLER_TURNS:
            print_fn("Maximum call length reached. Type /end to finish.")
            continue

        try:
            answer = agent.reply(line)
        except (AgentError, anthropic.APIError) as error:
            print_fn(f"The assistant could not reply ({type(error).__name__}): "
                     f"{error}. Try again.")
            continue
        caller_turns += 1
        print_fn(f"AI: {answer}")

    if caller_turns == 0:
        print_fn("Nothing to summarise: the caller said nothing.")
        return 0

    transcript = agent.transcript()
    print_fn("\nCreating the call summary...\n")
    try:
        lead = extract(transcript)
    except (ExtractionError, ValueError, anthropic.APIError) as error:
        print_fn(f"Extraction failed: {error}")
        return 1

    summary = format_summary(lead)
    print_fn(summary)

    if save:
        OUTPUT_DIR.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        (OUTPUT_DIR / f"rehearsal_{stamp}_transcript.txt").write_text(
            transcript + "\n", encoding="utf-8"
        )
        (OUTPUT_DIR / f"rehearsal_{stamp}_summary.txt").write_text(
            summary + "\n", encoding="utf-8"
        )
        print_fn(f"\nSaved to {OUTPUT_DIR}/ (rehearsal_{stamp}_*.txt)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Rehearse a call with the AI assistant by typing as the caller."
    )
    parser.add_argument("--facts", default=None,
                        help="path to the approved-facts file")
    parser.add_argument("--save", action="store_true",
                        help="save the transcript and summary into output/")
    args = parser.parse_args(argv)

    try:
        facts = load_facts(args.facts)
    except (OSError, ValueError) as error:
        print(f"Could not load the facts file: {error}")
        return 1

    return run_call(Agent(facts), save=args.save)


if __name__ == "__main__":
    sys.exit(main())
"""Builds the text to paste into a voice platform (for example Retell).

Writes two files into the output folder:
    voice_agent_prompt.txt   - the agent's instructions plus the approved facts
    voice_begin_message.txt  - the greeting the agent says first

Usage:
    python -m call_agent.export_prompt [--facts PATH] [--out FOLDER]
"""

import argparse
import sys
from pathlib import Path

from .agent import GREETING, INSTRUCTIONS, load_facts

OUTPUT_DIR = Path("output")
PROMPT_FILE = "voice_agent_prompt.txt"
GREETING_FILE = "voice_begin_message.txt"

# Notes meant for humans, not for the assistant.
SECTIONS_TO_DROP = ("change log", "upgrade checklist for the owner review")

SPEECH_ADDENDUM = """Speaking on the phone:
- Your words are turned into speech, so write exactly what you would say \
aloud. Use plain sentences, and never use symbols, bullet points, or \
formatting.
- The caller's words come from speech recognition and may contain mistakes. \
If a name, number, or address sounds unclear, politely ask the caller to \
repeat it or spell it.
- After the caller gives a phone number or email address, repeat it back \
slowly to confirm it. Say phone numbers digit by digit in small groups.
- Do not read out web addresses or long email addresses unless the caller \
asks; offer to have the team send them.
- If the caller interrupts, stop and listen. If the line goes quiet, gently \
ask whether they are still there.
- Keep answers short, ideally under about 25 words.
- Always ask the caller to say their phone number aloud, even if they say \
to use the number they are calling from, because you cannot see their \
caller ID. Never say you have noted the number they are calling from.
- After you say goodbye, end the call. Do not keep asking whether the \
caller is still there once you have said goodbye.
- The call has already begun with your greeting. Never repeat the greeting."""


def strip_sections(facts: str, drop=SECTIONS_TO_DROP) -> str:
    """Remove whole '## ' sections whose heading starts with a dropped title."""
    kept = []
    skipping = False
    for line in facts.splitlines():
        if line.startswith("## "):
            title = line[3:].strip().lower()
            skipping = any(title.startswith(name) for name in drop)
        if not skipping:
            kept.append(line)
    return "\n".join(kept).strip() + "\n"


def build_voice_prompt(facts: str) -> str:
    cleaned = strip_sections(facts)
    return (
        f"{INSTRUCTIONS}\n\n{SPEECH_ADDENDUM}\n\n"
        f"<approved_facts>\n{cleaned}</approved_facts>\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create the text to paste into a voice platform."
    )
    parser.add_argument("--facts", default=None, help="path to the facts file")
    parser.add_argument("--out", default=str(OUTPUT_DIR), help="output folder")
    args = parser.parse_args(argv)

    try:
        facts = load_facts(args.facts)
    except (OSError, ValueError) as error:
        print(f"Could not load the facts file: {error}")
        return 1

    prompt = build_voice_prompt(facts)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / PROMPT_FILE).write_text(prompt, encoding="utf-8")
    (out_dir / GREETING_FILE).write_text(GREETING + "\n", encoding="utf-8")

    print(f"Wrote {out_dir / PROMPT_FILE} "
          f"({len(prompt)} characters, about {len(prompt.split())} words)")
    print(f"Wrote {out_dir / GREETING_FILE}")
    if "{{" in prompt:
        print("WARNING: the prompt contains '{{'. Voice platforms may treat "
              "double curly braces as variables. Check where it appears.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
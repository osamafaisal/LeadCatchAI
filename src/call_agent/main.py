"""Command-line tool: transcript in, readable call summary out.

Usage:
    python -m call_agent.main <transcript.txt> [more files...] [--save]
"""

import argparse
import sys
from glob import glob
from pathlib import Path

import anthropic

from .extractor import ExtractionError, extract_lead
from .summary import format_summary

OUTPUT_DIR = Path("output")


def process_file(path: Path, save: bool = False) -> bool:
    """Process one transcript. Returns True on success, False on failure."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        print(f"Could not read {path}: {error}")
        return False

    try:
        lead = extract_lead(text)
    except (ExtractionError, ValueError) as error:
        print(f"Extraction failed for {path.name}: {error}")
        return False
    except anthropic.APIError as error:
        print(f"AI service problem for {path.name} ({type(error).__name__}): {error}")
        return False

    summary = format_summary(lead)
    print(f"Source: {path.name}\n")
    print(summary)
    print()

    if save:
        OUTPUT_DIR.mkdir(exist_ok=True)
        (OUTPUT_DIR / f"{path.stem}_summary.txt").write_text(
            summary + "\n", encoding="utf-8"
        )
        (OUTPUT_DIR / f"{path.stem}_lead.json").write_text(
            lead.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        print(f"Saved to {OUTPUT_DIR}/ as {path.stem}_summary.txt and "
              f"{path.stem}_lead.json\n")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Turn sales call transcripts into structured call summaries."
    )
    parser.add_argument("paths", nargs="+",
                        help="transcript file(s); wildcards like *.txt work")
    parser.add_argument("--save", action="store_true",
                        help="also save results into the output/ folder")
    args = parser.parse_args(argv)

    paths: list[Path] = []
    for pattern in args.paths:
        matches = sorted(glob(pattern))
        paths.extend(Path(m) for m in (matches or [pattern]))

    failures = sum(not process_file(p, save=args.save) for p in paths)
    if failures:
        print(f"{failures} of {len(paths)} file(s) failed.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
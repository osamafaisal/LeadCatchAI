from pathlib import Path

import pytest

TRANSCRIPT_DIR = Path(__file__).parent.parent / "data" / "sample_transcripts"

FILES = [
    "01_roofing_hot_lead.txt",
    "02_vague_inquiry.txt",
    "03_pricing_only.txt",
]


@pytest.mark.parametrize("filename", FILES)
def test_transcript_exists_and_looks_right(filename):
    text = (TRANSCRIPT_DIR / filename).read_text(encoding="utf-8")
    assert text.strip()
    assert "AI:" in text and "Caller:" in text
    # The agent must identify itself as an AI assistant.
    assert "AI assistant" in text
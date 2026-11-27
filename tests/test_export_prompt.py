from call_agent import export_prompt as ep
from call_agent.agent import GREETING, INSTRUCTIONS

FACTS = """# A-10 Contracting: approved facts

## Services
- Decks

## Change log
| 0.1 | first version |

## Upgrade checklist for the owner review
- [ ] confirm things

## Quotes
- Free quotes
"""


def test_strip_sections_removes_human_notes_and_keeps_the_rest():
    cleaned = ep.strip_sections(FACTS)
    assert "# A-10 Contracting: approved facts" in cleaned
    assert "## Services" in cleaned
    assert "## Quotes" in cleaned
    assert "Free quotes" in cleaned
    assert "Change log" not in cleaned
    assert "confirm things" not in cleaned


def test_strip_sections_leaves_text_without_those_sections_alone():
    text = "# Title\n\n## Services\n- Decks\n"
    assert ep.strip_sections(text) == text


def test_voice_prompt_contains_all_the_parts():
    prompt = ep.build_voice_prompt(FACTS)
    assert INSTRUCTIONS in prompt
    assert ep.SPEECH_ADDENDUM in prompt
    assert "<approved_facts>\n# A-10 Contracting" in prompt
    assert prompt.rstrip().endswith("</approved_facts>")
    assert "Change log" not in prompt


def test_main_writes_both_files(tmp_path):
    facts_file = tmp_path / "facts.md"
    facts_file.write_text(FACTS, encoding="utf-8")
    out = tmp_path / "out"
    code = ep.main(["--facts", str(facts_file), "--out", str(out)])
    assert code == 0
    assert "approved_facts" in (out / ep.PROMPT_FILE).read_text(encoding="utf-8")
    assert (out / ep.GREETING_FILE).read_text(encoding="utf-8").strip() == GREETING


def test_main_fails_cleanly_when_the_facts_file_is_missing(tmp_path, capsys):
    code = ep.main(["--facts", str(tmp_path / "nope.md"), "--out", str(tmp_path)])
    assert code == 1
    assert "Could not load the facts file" in capsys.readouterr().out


def test_main_warns_about_double_curly_braces(tmp_path, capsys):
    facts_file = tmp_path / "facts.md"
    facts_file.write_text("## Services\n- Hello {{name}}\n", encoding="utf-8")
    code = ep.main(["--facts", str(facts_file), "--out", str(tmp_path / "out")])
    assert code == 0
    assert "WARNING" in capsys.readouterr().out


def test_real_facts_file_exports_without_braces():
    prompt = ep.build_voice_prompt(ep.load_facts())
    assert "A-10 Contracting" in prompt
    assert "{{" not in prompt
    assert "Upgrade checklist" not in prompt

def test_speech_rules_cover_caller_id_and_ending_the_call():
    assert "caller ID" in ep.SPEECH_ADDENDUM
    assert "end the call" in ep.SPEECH_ADDENDUM
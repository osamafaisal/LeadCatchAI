from types import SimpleNamespace

from call_agent import rehearse as rh
from call_agent.agent import Agent
from call_agent.extractor import ExtractionError
from call_agent.models import Lead


class FakeMessages:
    def create(self, **kwargs):
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text="Got it. What is your name?")]
        )


class FakeClient:
    messages = FakeMessages()


def make_agent():
    return Agent("facts", client=FakeClient(), model="test-model")


def scripted(*lines):
    items = iter(lines)

    def fake_input(prompt=""):
        try:
            return next(items)
        except StopIteration:
            raise EOFError

    return fake_input


def run(lines, extract=None, save=False):
    printed = []
    code = rh.run_call(
        make_agent(),
        extract=extract or (lambda text: Lead(prospect_name="Dana Whitfield")),
        input_fn=scripted(*lines),
        print_fn=printed.append,
        save=save,
    )
    return code, "\n".join(printed)


def test_full_call_ends_with_a_summary():
    code, output = run(["I need a deck", "/end"])
    assert code == 0
    assert "Got it. What is your name?" in output
    assert "CALL SUMMARY" in output
    assert "Dana Whitfield" in output


def test_quit_leaves_without_extraction():
    def should_not_run(text):
        raise AssertionError("extract must not be called")

    code, output = run(["I need a deck", "/quit"], extract=should_not_run)
    assert code == 0
    assert "Leaving without a summary." in output


def test_end_without_any_caller_message_does_not_extract():
    def should_not_run(text):
        raise AssertionError("extract must not be called")

    code, output = run(["/end"], extract=should_not_run)
    assert code == 0
    assert "Nothing to summarise" in output


def test_extraction_failure_returns_1():
    def fail(text):
        raise ExtractionError("boom")

    code, output = run(["I need a deck", "/end"], extract=fail)
    assert code == 1
    assert "Extraction failed" in output


def test_save_writes_transcript_and_summary(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, _ = run(["I need a deck", "/end"], save=True)
    assert code == 0
    names = sorted(p.name for p in (tmp_path / "output").iterdir())
    assert len(names) == 2
    assert names[0].endswith("_summary.txt")
    assert names[1].endswith("_transcript.txt")


def test_closing_the_input_stream_leaves_quietly():
    code, output = run([])
    assert code == 0
    assert "Leaving without a summary." in output
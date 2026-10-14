from call_agent import main as cli
from call_agent.extractor import ExtractionError
from call_agent.models import Lead


def fake_extract(text):
    if "BAD" in text:
        raise ExtractionError("fake failure")
    return Lead(prospect_name="Dana Whitfield")


def test_process_file_prints_and_saves(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "extract_lead", fake_extract)
    transcript = tmp_path / "call.txt"
    transcript.write_text("AI: hi\nCaller: hello", encoding="utf-8")

    assert cli.process_file(transcript, save=True) is True
    assert "Dana Whitfield" in capsys.readouterr().out
    assert (tmp_path / "output" / "call_summary.txt").exists()
    assert (tmp_path / "output" / "call_lead.json").exists()


def test_without_save_no_files_are_created(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "extract_lead", fake_extract)
    transcript = tmp_path / "call.txt"
    transcript.write_text("AI: hi", encoding="utf-8")

    assert cli.process_file(transcript, save=False) is True
    assert not (tmp_path / "output").exists()


def test_missing_file_returns_false(tmp_path, capsys):
    assert cli.process_file(tmp_path / "nope.txt") is False
    assert "Could not read" in capsys.readouterr().out


def test_extraction_failure_returns_false(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "extract_lead", fake_extract)
    transcript = tmp_path / "bad.txt"
    transcript.write_text("BAD", encoding="utf-8")

    assert cli.process_file(transcript) is False
    assert "Extraction failed" in capsys.readouterr().out


def test_main_continues_after_a_failure_and_returns_1(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "extract_lead", fake_extract)
    good = tmp_path / "good.txt"
    bad = tmp_path / "bad.txt"
    good.write_text("AI: hi", encoding="utf-8")
    bad.write_text("BAD", encoding="utf-8")

    assert cli.main([str(bad), str(good)]) == 1
    out = capsys.readouterr().out
    assert "Dana Whitfield" in out
    assert "1 of 2 file(s) failed." in out
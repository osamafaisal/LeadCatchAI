from datetime import datetime
from pathlib import Path

import pytest

from call_agent import db
from call_agent.models import Lead


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test.db"


def test_init_creates_file_and_folder(tmp_path):
    path = tmp_path / "nested" / "test.db"
    db.init_db(path)
    assert path.exists()


def test_init_twice_keeps_existing_data(db_path):
    lead_id = db.save_lead(Lead(prospect_name="Dana"), "summary", db_path)
    db.init_db(db_path)
    assert db.get_lead(lead_id, db_path) is not None


def test_save_and_get_round_trip(db_path):
    lead = Lead(
        prospect_name="Dana Whitfield",
        email="dana@example.com",
        urgency="high",
        unanswered_questions=["Do you offer financing?"],
    )
    lead_id = db.save_lead(lead, "CALL SUMMARY text", db_path)

    stored = db.get_lead(lead_id, db_path)
    assert stored.id == lead_id
    assert stored.lead == lead
    assert stored.summary == "CALL SUMMARY text"
    datetime.fromisoformat(stored.created_at)  # must be a valid timestamp


def test_ids_increase(db_path):
    first = db.save_lead(Lead(), "a", db_path)
    second = db.save_lead(Lead(), "b", db_path)
    assert second > first


def test_get_missing_lead_returns_none(db_path):
    assert db.get_lead(999, db_path) is None


def test_list_is_newest_first(db_path):
    for name in ("A", "B", "C"):
        db.save_lead(Lead(prospect_name=name), "s", db_path)
    names = [s.lead.prospect_name for s in db.list_leads(db_path=db_path)]
    assert names == ["C", "B", "A"]


def test_limit_and_offset(db_path):
    for name in ("A", "B", "C", "D"):
        db.save_lead(Lead(prospect_name=name), "s", db_path)
    page = db.list_leads(limit=2, offset=1, db_path=db_path)
    assert [s.lead.prospect_name for s in page] == ["C", "B"]


def test_empty_lead_round_trip_keeps_missing_info_safe(db_path):
    lead_id = db.save_lead(Lead(), "empty call", db_path)
    stored = db.get_lead(lead_id, db_path)
    assert stored.lead.prospect_name is None
    assert stored.lead.urgency.value == "unknown"
    assert stored.lead.unanswered_questions == []


def test_special_characters_are_stored_as_plain_text(db_path):
    nasty = "Robert'); DROP TABLE leads;--"
    db.save_lead(Lead(prospect_name=nasty), "s", db_path)
    leads = db.list_leads(db_path=db_path)  # table must still exist
    assert len(leads) == 1
    assert leads[0].lead.prospect_name == nasty


def test_bad_limit_or_offset_raises(db_path):
    with pytest.raises(ValueError):
        db.list_leads(limit=0, db_path=db_path)
    with pytest.raises(ValueError):
        db.list_leads(offset=-1, db_path=db_path)


def test_database_path_comes_from_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "env.db"))
    assert db.get_db_path() == tmp_path / "env.db"
    monkeypatch.delenv("DATABASE_PATH")
    assert db.get_db_path() == Path("data/leads.db")
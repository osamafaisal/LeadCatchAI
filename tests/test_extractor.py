from types import SimpleNamespace

import pytest

from call_agent.extractor import ExtractionError, extract_lead


class FakeMessages:
    def __init__(self, content):
        self.content = content
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=self.content)


class FakeClient:
    def __init__(self, content):
        self.messages = FakeMessages(content)


def tool_block(data):
    return SimpleNamespace(type="tool_use", name="record_lead", input=data)


def test_valid_tool_answer_becomes_lead():
    client = FakeClient([tool_block({
        "prospect_name": "Dana Whitfield",
        "urgency": "high",
        "unanswered_questions": ["Do you offer financing?"],
    })])
    lead = extract_lead("AI: hello\nCaller: hi", client=client, model="test-model")
    assert lead.prospect_name == "Dana Whitfield"
    assert lead.urgency.value == "high"
    assert lead.unanswered_questions == ["Do you offer financing?"]


def test_empty_answer_gives_safe_empty_lead():
    client = FakeClient([tool_block({})])
    lead = extract_lead("AI: hello", client=client, model="test-model")
    assert lead.prospect_name is None
    assert lead.urgency.value == "unknown"
    assert len(lead.missing_fields()) == 10


def test_placeholder_values_become_none():
    client = FakeClient([tool_block({"budget": "Not discussed", "company": "N/A"})])
    lead = extract_lead("AI: hello", client=client, model="test-model")
    assert lead.budget is None
    assert lead.company is None


def test_no_tool_block_raises():
    client = FakeClient([SimpleNamespace(type="text", text="Sorry, I can't.")])
    with pytest.raises(ExtractionError):
        extract_lead("AI: hello", client=client, model="test-model")


def test_invalid_data_raises():
    client = FakeClient([tool_block({"email": "not-an-email"})])
    with pytest.raises(ExtractionError):
        extract_lead("AI: hello", client=client, model="test-model")


def test_unexpected_field_raises():
    client = FakeClient([tool_block({"favorite_color": "blue"})])
    with pytest.raises(ExtractionError):
        extract_lead("AI: hello", client=client, model="test-model")


def test_empty_transcript_raises_without_calling_ai():
    client = FakeClient([tool_block({})])
    with pytest.raises(ValueError):
        extract_lead("   ", client=client, model="test-model")
    assert client.messages.calls == []


def test_request_wraps_transcript_and_forces_tool():
    client = FakeClient([tool_block({})])
    extract_lead("AI: hello", client=client, model="test-model")
    call = client.messages.calls[0]
    assert call["model"] == "test-model"
    assert "<transcript>" in call["messages"][0]["content"]
    assert call["tool_choice"] == {"type": "tool", "name": "record_lead"}
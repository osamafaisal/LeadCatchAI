from types import SimpleNamespace

import pytest

from call_agent import agent as ag


class FakeMessages:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        text = self.answers.pop(0)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


class FakeClient:
    def __init__(self, answers):
        self.messages = FakeMessages(answers)


def make_agent(answers):
    client = FakeClient(answers)
    return ag.Agent("FACTS GO HERE", client=client, model="test-model"), client


def test_greeting_identifies_the_ai_and_the_business():
    assert "A-10 Contracting" in ag.GREETING
    assert "AI assistant" in ag.GREETING


def test_system_prompt_contains_facts_and_key_rules():
    prompt = ag.build_system_prompt("FACTS GO HERE")
    assert "<approved_facts>\nFACTS GO HERE\n</approved_facts>" in prompt
    assert "Never quote prices" in prompt
    assert "911" in prompt
    assert "Never claim to be human" in prompt


def test_messages_start_with_user_and_alternate():
    agent, client = make_agent(["Sure, what is your name?", "Thanks."])
    agent.reply("I need a deck")
    agent.reply("Sam")
    roles = [m["role"] for m in client.messages.calls[1]["messages"]]
    assert roles == ["user", "assistant", "user", "assistant", "user"]
    assert client.messages.calls[0]["model"] == "test-model"


def test_reply_returns_text_and_records_the_turns():
    agent, _ = make_agent(["Happy to help. What is your name?"])
    answer = agent.reply("  I need a deck  ")
    assert answer == "Happy to help. What is your name?"
    assert agent.turns[-2:] == [
        ("Caller", "I need a deck"),
        ("AI", "Happy to help. What is your name?"),
    ]


def test_empty_caller_text_is_rejected_without_calling_the_ai():
    agent, client = make_agent([])
    with pytest.raises(ValueError):
        agent.reply("   ")
    assert client.messages.calls == []


def test_empty_answer_raises_and_leaves_history_clean():
    agent, _ = make_agent(["   "])
    with pytest.raises(ag.AgentError):
        agent.reply("Hello")
    assert agent.turns == [("AI", ag.GREETING)]


def test_transcript_uses_the_sample_format():
    agent, _ = make_agent(["What is your name?"])
    agent.reply("I need a deck")
    assert agent.transcript().splitlines() == [
        f"AI: {ag.GREETING}",
        "Caller: I need a deck",
        "AI: What is your name?",
    ]


def test_missing_facts_file_raises(tmp_path):
    with pytest.raises(OSError):
        ag.load_facts(tmp_path / "nope.md")


def test_empty_facts_file_raises(tmp_path):
    empty = tmp_path / "empty.md"
    empty.write_text("   \n", encoding="utf-8")
    with pytest.raises(ValueError):
        ag.load_facts(empty)


def test_real_facts_file_loads():
    # Fails if the facts file is not at data/business/a10_contracting_facts.md
    assert "A-10 Contracting" in ag.load_facts()


def test_agent_model_setting_order(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_MODEL", "base-model")
    monkeypatch.delenv("AGENT_MODEL", raising=False)
    assert ag.Agent("f", client=FakeClient([])).model == "base-model"
    monkeypatch.setenv("AGENT_MODEL", "agent-model")
    assert ag.Agent("f", client=FakeClient([])).model == "agent-model"
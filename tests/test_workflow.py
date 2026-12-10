import os
import sys
import types

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import solution  # noqa: E402


class FakeLLM:
    """Returns the queued replies in order, then repeats the last one."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        text = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return types.SimpleNamespace(content=text)


def run(monkeypatch, ticket, replies):
    llm = FakeLLM(replies)
    monkeypatch.setattr(solution, "get_llm", lambda: llm)

    state = solution.build_graph().invoke({
        "ticket": ticket, "category": "", "priority": "", "assigned_team": "",
        "reply": "", "validation_status": "", "review_notes": "", "revision_count": 0,
    })

    return state, llm


@pytest.mark.parametrize("ticket, category, priority, team", [
    ("My WiFi not working since morning", "network", "high", "network team"),
    ("Excel application crash on start", "software", "medium", "application support team"),
    ("laptop not starting", "hardware", "medium", "hardware support team"),
    ("I got a suspicious email with a link", "security", "critical", "security team"),
    ("How do I book a meeting room?", "general", "low", "IT helpdesk"),
])
def test_classification_finds_keywords_inside_the_ticket(ticket, category, priority, team):
    result = solution.classify_ticket({"ticket": ticket})

    assert result == {"category": category, "priority": priority, "assigned_team": team}


def test_validation_lists_every_problem():
    state = {"reply": "word " * 100, "priority": "critical"}
    result = solution.validate_reply(state)

    assert result["validation_status"] == "needs_improvement"
    notes = result["review_notes"]
    assert "90 words" in notes and "security team" in notes and "next action" in notes


def test_a_good_reply_is_accepted():
    state = {"reply": "Please restart the router. The network team will investigate.", "priority": "high"}

    assert solution.validate_reply(state) == {"validation_status": "accepted", "review_notes": ""}


def test_critical_ticket_needs_the_words_security_team():
    state = {"reply": "Please do not click anything.", "priority": "critical"}

    assert solution.validate_reply(state)["validation_status"] == "needs_improvement"


def test_good_first_reply_needs_no_revision(monkeypatch):
    state, llm = run(monkeypatch, "wifi not working", ["Please restart the router. The network team will investigate."])

    assert state["validation_status"] == "accepted"
    assert state["revision_count"] == 0
    assert len(llm.prompts) == 1


def test_a_bad_reply_is_rewritten_with_the_review_notes(monkeypatch):
    state, llm = run(
        monkeypatch,
        "account hacked",
        [
            "Thanks for telling us.",
            "Please change your password now. The security team will investigate.",
        ],
    )

    assert state["validation_status"] == "accepted"
    assert state["revision_count"] == 1
    assert state["reply"].startswith("Please change your password")
    assert "security team" in llm.prompts[1]  # the review notes reached the rewrite prompt


def test_revisions_stop_after_the_limit(monkeypatch):
    state, llm = run(monkeypatch, "account hacked", ["Thanks."])

    assert state["validation_status"] == "needs_improvement"
    assert state["revision_count"] == solution.MAX_REVISIONS
    assert len(llm.prompts) == 1 + solution.MAX_REVISIONS


def test_text_of_handles_gemini_content_blocks():
    block_response = types.SimpleNamespace(content=[{"type": "text", "text": "Hello there"}])

    assert solution.text_of(block_response) == "Hello there"
    assert solution.text_of(types.SimpleNamespace(content="  Hi  ")) == "Hi"

import os
from typing import TypedDict
from dotenv import load_dotenv
from langgraph.graph import START, END, StateGraph

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

HELP_DESK_DATA = {
    "network": {
        "keywords": ["wifi not working", "no internet", "network down"],
        "priority": "high",
        "reply_guidance": "Acknowledge the outage and state that the network team will investigate.",
        "team": "network team",
    },
    "software": {
        "keywords": ["application crash", "software error", "app not opening"],
        "priority": "medium",
        "reply_guidance": "Acknowledge the software issue and ask the user to share the error message.",
        "team": "application support team",
    },
    "hardware": {
        "keywords": [
            "laptop not starting",
            "keyboard not working",
            "screen flickering",
        ],
        "priority": "medium",
        "reply_guidance": "Acknowledge the hardware problem and explain that a device check will be arranged.",
        "team": "hardware support team",
    },
    "security": {
        "keywords": ["suspicious email", "account hacked", "malware detected"],
        "priority": "critical",
        "reply_guidance": "Tell the user not to interact further and mention immediate security escalation.",
        "team": "security team",
    },
    "general": {
        "keywords": [],
        "priority": "low",
        "reply_guidance": "Acknowledge the request and provide a clear next step.",
        "team": "IT helpdesk",
    },
}


MAX_REVISIONS = 2
MAX_WORDS = 90
NEXT_STEP_WORDS = {"will", "please", "next", "team", "check", "investigate"}


class HelpdeskState(TypedDict):
    ticket: str
    category: str
    priority: str
    assigned_team: str
    reply: str
    validation_status: str  # "accepted" or "needs_improvement"
    review_notes: str
    revision_count: int


def get_llm():
    """Return the Gemini model. Imported here so the rest of the file can be
    used and tested without the Google package or an API key."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite", temperature=0, api_key=api_key
    )


def text_of(response) -> str:
    """The text of a model response. Gemini returns either a string or a list
    of content blocks, and the old code took one character of it."""
    content = response.content

    if isinstance(content, str):
        return content.strip()

    parts = []

    for block in content:
        if isinstance(block, dict):
            parts.append(block.get("text", ""))
        else:
            parts.append(str(block))

    return "".join(parts).strip()


def classify_ticket(state: HelpdeskState):
    ticket = state["ticket"].lower()

    for category, data in HELP_DESK_DATA.items():
        # The keyword has to appear in the ticket, not the other way round.
        if any(keyword in ticket for keyword in data["keywords"]):
            return {
                "category": category,
                "priority": data["priority"],
                "assigned_team": data["team"],
            }

    general = HELP_DESK_DATA["general"]

    return {
        "category": "general",
        "priority": general["priority"],
        "assigned_team": general["team"],
    }


def create_reply(state: HelpdeskState):
    llm = get_llm()
    prompt = f"""
    You are an IT helpdesk assistant.
    Ticket: {state['ticket']}
    Category: {state['category']}
    Priority: {state['priority']}
    Assigned team: {state['assigned_team']}
    Guidance: {HELP_DESK_DATA[state['category']]["reply_guidance"]}
    Write a polite reply under {MAX_WORDS} words.
    Include a clear next step, and if the priority is critical mention the words "security team".
    """
    return {"reply": text_of(llm.invoke(prompt))}


def validate_reply(state: HelpdeskState):
    """Check the reply and say what is wrong with it, all at once."""
    reply = state["reply"]
    problems = []

    if len(reply.split()) > MAX_WORDS:
        problems.append(f"Keep the reply within {MAX_WORDS} words.")

    if state["priority"] == "critical" and "security team" not in reply.lower():
        problems.append('Mention the "security team" for this critical ticket.')

    words = {word.strip(".,!?;:").lower() for word in reply.split()}

    if not words & NEXT_STEP_WORDS:
        problems.append("Add one clear next action for the employee.")

    if problems:
        return {
            "validation_status": "needs_improvement",
            "review_notes": " ".join(problems),
        }

    return {"validation_status": "accepted", "review_notes": ""}


def improve_reply(state: HelpdeskState):
    llm = get_llm()
    prompt = f"""Rewrite this helpdesk reply so that it fixes the review notes.
    Reply: {state['reply']}
    Review notes: {state['review_notes']}
    Keep it under {MAX_WORDS} words. Return only the revised reply."""

    return {
        "reply": text_of(llm.invoke(prompt)),
        "revision_count": state["revision_count"] + 1,
    }


def route_after_validation(state: HelpdeskState):
    if (
        state["validation_status"] == "needs_improvement"
        and state["revision_count"] < MAX_REVISIONS
    ):
        return "need_improve"

    return "end"


def build_graph():
    graph = StateGraph(HelpdeskState)
    graph.add_node("classify_ticket", classify_ticket)
    graph.add_node("create_reply", create_reply)
    graph.add_node("validate_reply", validate_reply)
    graph.add_node("improve_reply", improve_reply)

    graph.add_edge(START, "classify_ticket")
    graph.add_edge("classify_ticket", "create_reply")
    graph.add_edge("create_reply", "validate_reply")
    graph.add_conditional_edges(
        "validate_reply",
        route_after_validation,
        {"need_improve": "improve_reply", "end": END},
    )
    graph.add_edge("improve_reply", "validate_reply")

    return graph.compile()


def main():
    app = build_graph()
    user_input = input("Describe the problem: ")
    initial_state = {
        "ticket": user_input,
        "category": "",
        "priority": "",
        "assigned_team": "",
        "reply": "",
        "validation_status": "",
        "review_notes": "",
        "revision_count": 0,
    }
    final_state = app.invoke(initial_state)

    for key in ["category", "priority", "assigned_team", "validation_status", "revision_count", "reply"]:
        print(f"{key}: {final_state[key]}")


if __name__ == "__main__":
    main()

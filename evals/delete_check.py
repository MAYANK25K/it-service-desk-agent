import sqlite3
import tempfile
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage

from agents import graph as graph_module
from agents import tools
from agents.persistence import open_checkpointer
from api.main import create_app

PROPOSAL = {
    "tool_name": "create_ticket",
    "args": {"title": "VPN outage", "description": "Users cannot connect to the VPN", "priority": "P2"},
    "risk": "low",
    "impact_summary": "Creates a ticket.",
}


def fake_supervisor(state):
    return {"intent": "action" if "ticket" in state["messages"][-1].content else "general"}


def fake_responder(state):
    return {"messages": [AIMessage(content="Hi there")]}


def fake_planner(state):
    return {"messages": [AIMessage(content="prepared")], "pending_action": PROPOSAL, "approval_status": None}


def make_env():
    tools.OPS_DB = Path(tempfile.mkdtemp()) / "delete_check.db"
    tools.create_ticket.invoke(
        {"title": "Seed ticket", "description": "Seed ticket for the delete check", "priority": "P4"}
    )
    graph_module.supervisor_node = fake_supervisor
    graph_module.direct_responder_node = fake_responder
    graph_module.action_planner_node = fake_planner
    checkpointer = open_checkpointer(Path(tempfile.mkdtemp()) / "delete_check.sqlite")
    graph = graph_module.build_graph(checkpointer)
    return TestClient(create_app(checkpointer, graph)), graph


def start(graph, text) -> str:
    thread = str(uuid.uuid4())
    graph.invoke({"messages": [HumanMessage(content=text)]}, {"configurable": {"thread_id": thread}})
    return thread


def thread_ids(client) -> set[str]:
    return {t["thread_id"] for t in client.get("/api/threads").json()["threads"]}


def ticket_count() -> int:
    with sqlite3.connect(tools.OPS_DB) as conn:
        return conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]


def case_delete_removes_the_conversation():
    client, graph = make_env()
    thread = start(graph, "hello")
    with client:
        before = thread in thread_ids(client)
        response = client.delete(f"/api/threads/{thread}")
        after = thread in thread_ids(client)
        history = client.get(f"/api/threads/{thread}/messages")
    return before and response.status_code == 204 and response.content == b"" and not after and history.status_code == 404


def case_other_conversations_are_untouched():
    client, graph = make_env()
    keep, drop = start(graph, "hello"), start(graph, "hello again")
    with client:
        keep_before = client.get(f"/api/threads/{keep}/messages").json()
        client.delete(f"/api/threads/{drop}")
        keep_after = client.get(f"/api/threads/{keep}/messages").json()
        remaining = thread_ids(client)
    return keep_before == keep_after and remaining == {keep}


def case_unknown_and_repeated_deletes_are_404():
    client, graph = make_env()
    thread = start(graph, "hello")
    with client:
        unknown = client.delete(f"/api/threads/{uuid.uuid4()}")
        first = client.delete(f"/api/threads/{thread}")
        second = client.delete(f"/api/threads/{thread}")
    return unknown.status_code == 404 and first.status_code == 204 and second.status_code == 404


def case_waiting_action_is_discarded_not_run():
    client, graph = make_env()
    thread = start(graph, "open a ticket")
    with client:
        waiting = client.get(f"/api/threads/{thread}/messages").json()["awaiting_approval"]
        deleted = client.delete(f"/api/threads/{thread}")
        late = client.post(f"/api/threads/{thread}/decision", json={"decision": "approve"})
    return waiting and deleted.status_code == 204 and late.status_code == 409 and ticket_count() == 1


def case_deleting_a_conversation_keeps_its_tickets():
    client, graph = make_env()
    thread = start(graph, "open a ticket")
    with client:
        client.post(f"/api/threads/{thread}/decision", json={"decision": "approve"})
        created = ticket_count()
        deleted = client.delete(f"/api/threads/{thread}")
    return created == 2 and deleted.status_code == 204 and ticket_count() == 2


def case_busy_conversation_cannot_be_deleted():
    client, graph = make_env()
    thread = start(graph, "hello")
    with client:
        client.app.state.active_chats.add(thread)
        busy = client.delete(f"/api/threads/{thread}")
        still_there = thread in thread_ids(client)
        client.app.state.active_chats.discard(thread)
        free = client.delete(f"/api/threads/{thread}")
    return busy.status_code == 409 and still_there and free.status_code == 204


def case_finished_chat_releases_the_conversation():
    client, graph = make_env()
    thread = start(graph, "hello")
    with client:
        reply = client.post(f"/api/threads/{thread}/chat", json={"message": "hello again"})
        released = client.app.state.active_chats == set()
        deleted = client.delete(f"/api/threads/{thread}")
    return reply.status_code == 200 and "event: done" in reply.text and released and deleted.status_code == 204


CASES = [
    ("Delete removes the conversation from the list and from history", case_delete_removes_the_conversation),
    ("Other conversations are untouched", case_other_conversations_are_untouched),
    ("Unknown and repeated deletes return 404", case_unknown_and_repeated_deletes_are_404),
    ("A waiting action is discarded, not run", case_waiting_action_is_discarded_not_run),
    ("Deleting a conversation keeps the tickets it created", case_deleting_a_conversation_keeps_its_tickets),
    ("A conversation that is mid-reply cannot be deleted", case_busy_conversation_cannot_be_deleted),
    ("A finished chat releases the conversation for deletion", case_finished_chat_releases_the_conversation),
]


def main() -> None:
    passed = 0
    for name, case in CASES:
        ok = case()
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"\nPassed {passed}/{len(CASES)}")


if __name__ == "__main__":
    main()
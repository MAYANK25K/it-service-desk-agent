import logging
import tempfile
import threading
import time
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph

from agents.persistence import open_checkpointer
from agents.state import AgentChatState
from api.main import create_app


def build_client(delay: float, fail: bool = False):
    def node(state):
        time.sleep(delay)
        if fail:
            raise ConnectionError("Failed to connect to Ollama")
        return {"messages": [AIMessage(content=f"reply to {len(state['messages'])} messages")]}

    builder = StateGraph(AgentChatState)
    builder.add_node("supervisor", node)
    builder.add_edge(START, "supervisor")
    builder.add_edge("supervisor", END)
    saver = open_checkpointer(Path(tempfile.mkdtemp()) / "chat_guard_check.sqlite")
    graph = builder.compile(checkpointer=saver)
    return TestClient(create_app(checkpointer=saver, graph=graph))


def two_overlapping_chats(client, thread):
    codes = {}

    def send(name, text):
        codes[name] = client.post(f"/api/threads/{thread}/chat", json={"message": text}).status_code

    first = threading.Thread(target=send, args=("first", "first question"))
    second = threading.Thread(target=send, args=("second", "second question"))
    first.start()
    time.sleep(0.4)
    second.start()
    first.join()
    second.join()
    return codes


def case_second_chat_while_busy_is_refused():
    with build_client(delay=1.5) as client:
        codes = two_overlapping_chats(client, str(uuid.uuid4()))
    return codes == {"first": 200, "second": 409}


def case_refused_chat_leaves_a_clean_history():
    with build_client(delay=1.5) as client:
        thread = str(uuid.uuid4())
        two_overlapping_chats(client, thread)
        roles = [m["role"] for m in client.get(f"/api/threads/{thread}/messages").json()["messages"]]
    return roles == ["user", "assistant"]


def case_conversation_is_free_again_after_a_reply():
    with build_client(delay=0.2) as client:
        thread = str(uuid.uuid4())
        first = client.post(f"/api/threads/{thread}/chat", json={"message": "one"}).status_code
        second = client.post(f"/api/threads/{thread}/chat", json={"message": "two"}).status_code
    return (first, second) == (200, 200)


def case_conversation_is_free_again_after_a_failure():
    with build_client(delay=0.1, fail=True) as client:
        thread = str(uuid.uuid4())
        first = client.post(f"/api/threads/{thread}/chat", json={"message": "one"})
        second = client.post(f"/api/threads/{thread}/chat", json={"message": "two"})
    return first.status_code == 200 and second.status_code == 200 and "event: error" in second.text


def case_other_conversations_are_not_blocked():
    with build_client(delay=1.0) as client:
        codes = {}

        def send(name, thread):
            codes[name] = client.post(f"/api/threads/{thread}/chat", json={"message": "hi"}).status_code

        a = threading.Thread(target=send, args=("a", str(uuid.uuid4())))
        b = threading.Thread(target=send, args=("b", str(uuid.uuid4())))
        a.start()
        time.sleep(0.3)
        b.start()
        a.join()
        b.join()
    return codes == {"a": 200, "b": 200}


CASES = [
    ("A second chat on a busy conversation is refused (409)", case_second_chat_while_busy_is_refused),
    ("A refused chat leaves one question and one reply", case_refused_chat_leaves_a_clean_history),
    ("The conversation is free again after a reply", case_conversation_is_free_again_after_a_reply),
    ("The conversation is free again after a failure", case_conversation_is_free_again_after_a_failure),
    ("Other conversations are not blocked", case_other_conversations_are_not_blocked),
]


def main() -> None:
    logging.getLogger("api.sse").setLevel(logging.CRITICAL)  # the failure case is intentional
    passed = 0
    for name, case in CASES:
        ok = case()
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"\nPassed {passed}/{len(CASES)}")


if __name__ == "__main__":
    main()

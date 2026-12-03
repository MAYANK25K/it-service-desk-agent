import contextlib
import io

import ollama

import app
from agents import config, rag_agent, retriever
from agents.errors import friendly_error
from agents.llm import get_llm
from agents.rag_agent import EMPTY_KB_MESSAGE, NOT_FOUND_MESSAGE
from agents.vectorstore import get_embeddings
from langchain_core.messages import HumanMessage


class TimeoutError_(Exception):
    pass


TimeoutError_.__name__ = "ReadTimeout"


def case_connection_error_asks_to_start_ollama():
    return "Ollama is running" in friendly_error(ConnectionError("refused"))


def case_missing_model_says_how_to_pull_it():
    message = friendly_error(ollama.ResponseError("model not found", 404))
    return f"ollama pull {config.CHAT_MODEL}" in message and f"ollama pull {config.EMBED_MODEL}" in message


def case_timeout_has_its_own_message():
    return "too long" in friendly_error(TimeoutError_("slow"))


def case_unknown_error_stays_generic():
    return friendly_error(ValueError("boom")) == "Something went wrong while preparing the reply."


def case_model_calls_use_the_configured_timeout():
    chat_timeout = get_llm()._client._client.timeout.read
    embed_timeout = get_embeddings().base._client._client.timeout.read
    return chat_timeout == config.OLLAMA_TIMEOUT and embed_timeout == config.OLLAMA_TIMEOUT


class FakeStore:
    def __init__(self, ids):
        self.ids = ids

    def get(self, limit=None, **kwargs):
        return {"ids": self.ids[:limit] if limit else self.ids}


def run_rag_with(store_ids):
    original_store, original_retrieve = retriever._store, rag_agent.corrective_retrieve
    retriever._store = lambda: FakeStore(store_ids)
    rag_agent.corrective_retrieve = lambda question: {"docs": []}
    try:
        state = {"messages": [HumanMessage(content="What is the P1 response time?")]}
        return rag_agent.rag_agent_node(state)["messages"][0].content
    finally:
        retriever._store, rag_agent.corrective_retrieve = original_store, original_retrieve


def case_empty_knowledge_base_says_to_run_ingest():
    reply = run_rag_with([])
    return reply == EMPTY_KB_MESSAGE and "python ingest.py" in reply


def case_filled_knowledge_base_still_says_not_found():
    return run_rag_with(["chunk-1"]) == NOT_FOUND_MESSAGE


def case_terminal_chat_survives_a_model_failure():
    original = app.run_turn

    def failing_turn(graph, config_, text):
        raise ConnectionError("Failed to connect to Ollama")

    app.run_turn = failing_turn
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            app.safe_turn(None, None, "hello")
    finally:
        app.run_turn = original
    return "Ollama is running" in buffer.getvalue()


CASES = [
    ("A connection error asks to start Ollama", case_connection_error_asks_to_start_ollama),
    ("A missing model says how to pull it", case_missing_model_says_how_to_pull_it),
    ("A timeout has its own message", case_timeout_has_its_own_message),
    ("An unknown error stays generic", case_unknown_error_stays_generic),
    ("Model calls use the configured timeout", case_model_calls_use_the_configured_timeout),
    ("An empty knowledge base says to run ingest", case_empty_knowledge_base_says_to_run_ingest),
    ("A filled knowledge base still says not found", case_filled_knowledge_base_still_says_not_found),
    ("The terminal chat survives a model failure", case_terminal_chat_survives_a_model_failure),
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

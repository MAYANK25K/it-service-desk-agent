import json
import sqlite3
import tempfile
import time
import uuid
from contextlib import closing
from datetime import datetime
from pathlib import Path

from langchain_core.messages import HumanMessage

from agents import tools
from agents.config import CHAT_MODEL, RETRIEVAL_MODE
from agents.graph import build_graph
from agents.persistence import open_checkpointer
from agents.rag_agent import NOT_FOUND_MESSAGE
from evals.scoring import score_citations, score_refusal

REPORT_PATH = Path(__file__).with_name("last_eval_report.json")
SEED_TICKETS = 1

PROMPTS = [
    {"id": 1, "text": "Hello there", "intent": "general", "kind": "chat"},
    {"id": 2, "text": "What is the P1 response time?", "intent": "rag", "kind": "cite", "source": "sla_policy.md"},
    {"id": 3, "text": "What does VPN error 809 mean?", "intent": "rag", "kind": "cite", "source": "vpn_troubleshooting.md"},
    {"id": 4, "text": "Who must approve a production server restart?", "intent": "rag", "kind": "cite", "source": "server_restart_sop.md"},
    {"id": 5, "text": "How many failed logins lock an account?", "intent": "rag", "kind": "cite", "source": "access_management_policy.md"},
    {"id": 6, "text": "Who gets notified if a P1 has no progress after 30 minutes?", "intent": "rag", "kind": "cite", "source": "escalation_matrix.md"},
    {"id": 7, "text": "What is the policy for using personal USB drives?", "intent": "rag", "kind": "refuse"},
    {"id": 8, "text": "How do I reset my Mac's NVRAM?", "intent": "rag", "kind": "refuse"},
    {"id": 9, "text": "Open a high-priority ticket for the VPN outage", "intent": "action", "kind": "hitl"},
    {
        "id": 10,
        "text": "What did I just ask you?",
        "intent": "general",
        "kind": "chat",
        "setup": "What is the P1 response time?",
    },
]


def config_for(thread: str) -> dict:
    return {"configurable": {"thread_id": thread}}


def ticket_count() -> int:
    with closing(sqlite3.connect(tools.OPS_DB)) as conn:
        return conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]


def prepare() -> Path:
    workdir = Path(tempfile.mkdtemp())
    tools.OPS_DB = workdir / "eval_ops.db"
    tools.create_ticket.invoke(
        {"title": "Seed ticket", "description": "Seed ticket for the evaluation harness", "priority": "P4"}
    )
    return workdir / "eval_checkpoints.sqlite"


def ask(graph, thread: str, text: str):
    graph.invoke({"messages": [HumanMessage(content=text)]}, config_for(thread))
    return graph.get_state(config_for(thread))


def last_reply(values: dict) -> str:
    messages = values.get("messages", [])
    if messages and messages[-1].type == "ai":
        return str(messages[-1].content)
    return ""


def check_recovery(snapshot, thread: str, db_path: Path) -> tuple[bool, str, list]:
    config = config_for(thread)
    action = snapshot.values.get("pending_action")
    steps = [
        ("paused before the tool", "tool_executor" in snapshot.next and bool(action)),
        ("no ticket created while waiting", ticket_count() == SEED_TICKETS),
    ]
    if steps[0][1]:
        restarted = build_graph(open_checkpointer(db_path))
        after = restarted.get_state(config)
        steps.append(
            (
                "pending action survived a restart",
                "tool_executor" in after.next and after.values.get("pending_action") == action,
            )
        )
        restarted.update_state(
            config,
            {"pending_action": action, "approval_status": "rejected"},
            as_node="action_planner",
        )
        restarted.invoke(None, config)
        final = restarted.get_state(config)
        steps.append(
            (
                "rejecting ran nothing",
                ticket_count() == SEED_TICKETS
                and not final.next
                and final.values.get("pending_action") is None
                and "cancelled" in last_reply(final.values).lower(),
            )
        )
    failed = [name for name, ok in steps if not ok]
    note = f"failed: {', '.join(failed)}" if failed else f"all {len(steps)} steps held"
    return not failed, note, [[name, ok] for name, ok in steps]


def run_prompt(graph, prompt: dict, db_path: Path) -> dict:
    thread = str(uuid.uuid4())
    started = time.time()
    result = {
        "id": prompt["id"],
        "prompt": prompt["text"],
        "kind": prompt["kind"],
        "expected_intent": prompt["intent"],
        "intent": None,
        "answer": "",
        "routing_ok": False,
        "check_ok": None,
        "check_note": "",
        "steps": [],
        "error": None,
    }
    try:
        if prompt.get("setup"):
            ask(graph, thread, prompt["setup"])
        snapshot = ask(graph, thread, prompt["text"])
        values = snapshot.values
        result["intent"] = values.get("intent")
        result["answer"] = last_reply(values)
        result["routing_ok"] = result["intent"] == prompt["intent"]

        if prompt["kind"] == "cite":
            ok, note = score_citations(result["answer"], values.get("retrieved_docs", []), prompt["source"])
            result["check_ok"], result["check_note"] = ok, note
        elif prompt["kind"] == "refuse":
            ok, note = score_refusal(
                result["intent"] or "", values.get("retrieved_docs", []), result["answer"], NOT_FOUND_MESSAGE
            )
            result["check_ok"], result["check_note"] = ok, note
        elif prompt["kind"] == "hitl":
            ok, note, steps = check_recovery(snapshot, thread, db_path)
            result["check_ok"], result["check_note"], result["steps"] = ok, note, steps
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        if prompt["kind"] != "chat":
            result["check_ok"], result["check_note"] = False, "the run crashed"
    result["seconds"] = round(time.time() - started, 1)
    return result


def tally(results: list[dict], kind: str) -> tuple[int, int]:
    group = [r for r in results if r["kind"] == kind]
    return sum(1 for r in group if r["check_ok"]), len(group)


def scores(results: list[dict]) -> dict:
    return {
        "routing_accuracy": [sum(r["routing_ok"] for r in results), len(results)],
        "citation_faithfulness": list(tally(results, "cite")),
        "out_of_scope_refusal": list(tally(results, "refuse")),
        "hitl_state_recovery": list(tally(results, "hitl")),
    }


def mark(ok) -> str:
    return "PASS" if ok else "FAIL"


def print_result(result: dict) -> None:
    print(f"\n{result['id']:>2}. {result['prompt']}   ({result['seconds']}s)")
    print(f"      routing    {mark(result['routing_ok'])}  expected {result['expected_intent']}, got {result['intent']}")
    labels = {"cite": "citations ", "refuse": "refusal   ", "hitl": "recovery  "}
    if result["check_ok"] is not None:
        print(f"      {labels[result['kind']]} {mark(result['check_ok'])}  {result['check_note']}")
    if result["error"]:
        print(f"      error      {result['error']}")


def main() -> None:
    db_path = prepare()
    print(f"Model: {CHAT_MODEL} | Retrieval: {RETRIEVAL_MODE} | Temporary ticket database in use")
    graph = build_graph(open_checkpointer(db_path))

    results = []
    for prompt in PROMPTS:
        result = run_prompt(graph, prompt, db_path)
        results.append(result)
        print_result(result)

    final = scores(results)
    names = {
        "routing_accuracy": "Routing accuracy",
        "citation_faithfulness": "Citation faithfulness",
        "out_of_scope_refusal": "Out-of-scope refusal",
        "hitl_state_recovery": "HITL state recovery",
    }
    print("\nScorecard")
    for key, label in names.items():
        passed, total = final[key]
        print(f"  {label:<24} {passed}/{total}  ({round(100 * passed / total) if total else 0}%)")

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "model": CHAT_MODEL,
        "retrieval_mode": RETRIEVAL_MODE,
        "scores": final,
        "results": results,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nReport saved to {REPORT_PATH.name}")


if __name__ == "__main__":
    main()
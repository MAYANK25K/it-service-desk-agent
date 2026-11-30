import sys

from agents.config import RETRIEVAL_TOP_K
from agents.retriever import retrieve

SEARCH_DEPTH = 20

CASES = [
    ("How long until a P1 ticket gets a response?", "sla_policy.md", {"3"}),
    ("What is the resolution target for a P2 ticket?", "sla_policy.md", {"3"}),
    ("What does VPN error 809 mean?", "vpn_troubleshooting.md", {"3", "4.2"}),
    ("How long is a VPN certificate valid?", "vpn_troubleshooting.md", {"4.3"}),
    ("When can production servers be restarted?", "server_restart_sop.md", {"3"}),
    ("Who must approve a production server restart?", "server_restart_sop.md", {"2"}),
    ("How many failed logins lock an account?", "access_management_policy.md", {"4"}),
    ("What is the minimum password length?", "access_management_policy.md", {"2"}),
    ("Who gets notified if a P1 has no progress after 30 minutes?", "escalation_matrix.md", {"3"}),
    ("How often must stakeholders get P1 updates?", "incident_runbook.md", {"4"}),
]

EXACT_TERM_CASES = [
    ("error 691", "vpn_troubleshooting.md", {"3", "4.1"}),
    ("KB-VPN-014 certificate errors", "vpn_troubleshooting.md", {"3", "4.3"}),
    ("RUN-001 email outage", "incident_runbook.md", {"5.1"}),
    ("SOP-SRV-007 rollback", "server_restart_sop.md", {"7"}),
    ("POL-SLA-001 reporting", "sla_policy.md", {"6"}),
    ("POL-ESC-001 on-call contacts", "escalation_matrix.md", {"4"}),
    ("POL-SEC-004 offboarding", "access_management_policy.md", {"7"}),
    ("slow network", "incident_runbook.md", {"5.2"}),
]


def find_rank(question: str, source: str, refs: set[str], mode: str):
    results = retrieve(question, k=SEARCH_DEPTH, mode=mode)
    for rank, result in enumerate(results, start=1):
        if result["source"] == source and result["section_ref"] in refs:
            return rank
    return None


def is_hit(rank) -> bool:
    return rank is not None and rank <= RETRIEVAL_TOP_K


def show(rank) -> str:
    return str(rank) if rank else f">{SEARCH_DEPTH}"


def run_group(title: str, cases: list) -> tuple[int, int, int, int]:
    print(f"\n{title}")
    dense_hits = hybrid_hits = regressions = 0
    for question, source, refs in cases:
        dense = find_rank(question, source, refs, "dense")
        hybrid = find_rank(question, source, refs, "hybrid")
        dense_hits += is_hit(dense)
        hybrid_hits += is_hit(hybrid)

        note = ""
        if is_hit(dense) and not is_hit(hybrid):
            regressions += 1
            note = "  <-- REGRESSION"
        elif is_hit(hybrid) and not is_hit(dense):
            note = "  <-- gained"
        status = "PASS" if is_hit(hybrid) else "FAIL"
        print(f"{status}  dense={show(dense):<4} hybrid={show(hybrid):<4} {question}{note}")
    return dense_hits, hybrid_hits, regressions, len(cases)


def main() -> None:
    totals = [
        run_group("Natural questions", CASES),
        run_group("Exact terms and short keyword queries", EXACT_TERM_CASES),
    ]
    dense = sum(t[0] for t in totals)
    hybrid = sum(t[1] for t in totals)
    regressions = sum(t[2] for t in totals)
    count = sum(t[3] for t in totals)
    print(f"\nDense {dense}/{count} | Hybrid {hybrid}/{count} at top-{RETRIEVAL_TOP_K} | Regressions {regressions}")
    if regressions:
        sys.exit(1)


if __name__ == "__main__":
    main()
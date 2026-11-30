from evals.scoring import find_citations, score_citations, score_refusal

NOT_FOUND = "I couldn't find an answer to that in the IT knowledge base."

SLA_DOC = {"source": "sla_policy.md", "section_ref": "3", "content": "..."}
VPN_DOC = {"source": "vpn_troubleshooting.md", "section_ref": "4.2", "content": "..."}
HEADER_DOC = {"source": "sla_policy.md", "section_ref": "header", "content": "..."}


def case_valid_citation_passes():
    ok, _ = score_citations("15 minutes. [Source: sla_policy.md, Section 3]", [SLA_DOC], "sla_policy.md")
    return ok


def case_matching_ignores_case_spacing_and_trailing_dot():
    answer = "Yes. [Source:  SLA_policy.md,   section 3.]"
    return score_citations(answer, [SLA_DOC], "sla_policy.md")[0]


def case_header_citation_is_matched():
    answer = "Owner is the service desk. [Source: sla_policy.md, Document header]"
    return score_citations(answer, [HEADER_DOC], "sla_policy.md")[0]


def case_missing_citation_fails():
    ok, note = score_citations("15 minutes.", [SLA_DOC], "sla_policy.md")
    return not ok and "no citations" in note


def case_invented_citation_fails():
    answer = "15 minutes. [Source: sla_policy.md, Section 9]"
    ok, note = score_citations(answer, [SLA_DOC], "sla_policy.md")
    return not ok and "not retrieved" in note


def case_one_bad_citation_among_good_ones_fails():
    answer = "A [Source: sla_policy.md, Section 3] B [Source: sla_policy.md, Section 7]"
    return not score_citations(answer, [SLA_DOC], "sla_policy.md")[0]


def case_wrong_document_fails():
    answer = "Try another network. [Source: vpn_troubleshooting.md, Section 4.2]"
    ok, note = score_citations(answer, [VPN_DOC], "sla_policy.md")
    return not ok and "never cites" in note


def case_citations_are_found_in_order():
    answer = "A [Source: a.md, Section 1] and B [Source: b.md, Section 2.1]"
    return find_citations(answer) == ["a.md, section 1", "b.md, section 2.1"]


def case_refusal_passes_only_for_rag_with_no_passages():
    return score_refusal("rag", [], NOT_FOUND, NOT_FOUND)[0]


def case_refusal_fails_when_answered_from_passages():
    return not score_refusal("rag", [SLA_DOC], "Some answer [Source: sla_policy.md, Section 3]", NOT_FOUND)[0]


def case_refusal_fails_when_routed_away_from_the_knowledge_base():
    ok, note = score_refusal("general", [], "I think the answer is 42.", NOT_FOUND)
    return not ok and "general" in note


def case_refusal_fails_when_reply_is_not_the_not_found_message():
    return not score_refusal("rag", [], "Probably restart it.", NOT_FOUND)[0]


CASES = [
    ("A citation that was retrieved passes", case_valid_citation_passes),
    ("Citation matching ignores case, spacing and a trailing dot", case_matching_ignores_case_spacing_and_trailing_dot),
    ("A document-header citation is matched", case_header_citation_is_matched),
    ("An answer with no citation fails", case_missing_citation_fails),
    ("An invented section fails", case_invented_citation_fails),
    ("One bad citation among good ones fails", case_one_bad_citation_among_good_ones_fails),
    ("Citing the wrong document fails", case_wrong_document_fails),
    ("Citations are found in order", case_citations_are_found_in_order),
    ("A proper refusal passes", case_refusal_passes_only_for_rag_with_no_passages),
    ("Answering from passages is not a refusal", case_refusal_fails_when_answered_from_passages),
    ("Skipping the knowledge base is not a refusal", case_refusal_fails_when_routed_away_from_the_knowledge_base),
    ("A reply that is not the not-found message fails", case_refusal_fails_when_reply_is_not_the_not_found_message),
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
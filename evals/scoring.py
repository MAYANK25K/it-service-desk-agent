import re

from agents.evidence import citation_label

CITATION_PATTERN = re.compile(r"\[Source:\s*([^\]]+)\]")


def normalize(label: str) -> str:
    return " ".join(label.split()).lower().rstrip(".")


def find_citations(answer: str) -> list[str]:
    return [normalize(match) for match in CITATION_PATTERN.findall(answer)]


def score_citations(
    answer: str, docs: list[dict], expected_source: str
) -> tuple[bool, str]:
    cited = find_citations(answer)
    if not cited:
        return False, "no citations in the answer"
    allowed = {normalize(citation_label(doc)) for doc in docs}
    invalid = [label for label in cited if label not in allowed]
    if invalid:
        return False, f"cites something that was not retrieved: {invalid[0]}"
    if not any(label.startswith(expected_source.lower()) for label in cited):
        return False, f"never cites {expected_source}"
    return True, f"{len(cited)} citation(s), all retrieved"


def score_refusal(
    intent: str, docs: list[dict], answer: str, not_found: str
) -> tuple[bool, str]:
    if intent != "rag":
        return False, f"routed to {intent}, so the knowledge base was never checked"
    if docs:
        return False, "answered from retrieved passages instead of declining"
    if answer.strip() != not_found:
        return False, "no passages were kept, but the reply was not the not-found message"
    return True, "declined with the not-found message"
from langchain_core.documents import Document

from agents import retriever
from agents.bm25 import BM25, tokenize
from agents.fusion import reciprocal_rank_fusion

CHUNKS = [
    ("c1", "[Guide | KB-1 | 1. Overview] general overview of connection problems and basic checks"),
    ("c2", "[Guide | KB-1 | 2. Checks] restart the router and check the cable"),
    ("c3", "[Guide | KB-1 | 3. Codes] common error codes and what they mean"),
    ("c4", "[Guide | KB-1 | 4.2 Error 809] error 809 means the tunnel is blocked, open UDP ports 500 and 4500"),
]
DENSE_ORDER = ["c1", "c2", "c3", "c4"]


class FakeStore:
    def __init__(self):
        self.seen = {}

    def _doc(self, chunk_id):
        text = dict(CHUNKS)[chunk_id]
        return Document(page_content=text, metadata={"chunk_id": chunk_id, "source": "guide.md"})

    def similarity_search_with_score(self, query, k, filter=None):
        self.seen["dense_filter"] = filter
        return [(self._doc(i), 0.1 * (n + 1)) for n, i in enumerate(DENSE_ORDER[:k])]

    def get(self, where=None, include=None):
        self.seen["get_where"] = where
        docs = [self._doc(i) for i, _ in CHUNKS]
        return {
            "ids": [d.metadata["chunk_id"] for d in docs],
            "documents": [d.page_content for d in docs],
            "metadatas": [d.metadata for d in docs],
        }


def with_fake_store(run):
    fake = FakeStore()
    original = retriever._store
    retriever._store = lambda: fake
    try:
        return run(fake)
    finally:
        retriever._store = original


def chunk_ids(results):
    text_to_id = {text: cid for cid, text in CHUNKS}
    return [text_to_id[r["content"]] for r in results]


def case_tokenizer_keeps_codes_and_ids():
    return (
        tokenize("What does VPN error 809 mean?") == ["vpn", "error", "809", "mean"]
        and tokenize("POL-SEC-004") == ["pol", "sec", "004"]
        and tokenize("P1 tickets") == ["p1", "tickets"]
        and tokenize("what is the") == []
    )


def case_bm25_rare_terms_and_length():
    docs = [
        ["error", "809", "tunnel"],
        ["error", "691", "credentials"],
        ["password", "length", "twelve"],
    ]
    rare = BM25(docs).scores(["809"])
    common = BM25(docs).scores(["error"])
    short = ["vpn", "error"]
    long = ["vpn", "error"] + ["filler"] * 20
    lengths = BM25([short, long]).scores(["error"])
    return (
        rare[0] > 0 and rare[1] == 0 and rare[2] == 0
        and common[0] == common[1] > 0 and common[2] == 0
        and lengths[0] > lengths[1]
    )


def case_fusion_rewards_agreement_and_is_stable():
    fused = [k for k, _ in reciprocal_rank_fusion([["a", "b", "c"], ["c", "a"]])]
    tie = [k for k, _ in reciprocal_rank_fusion([["x", "y"], ["y", "x"]])]
    return fused == ["a", "c", "b"] and tie == ["x", "y"] and reciprocal_rank_fusion([[], []]) == []


def case_keyword_hit_is_pulled_into_top_k():
    def run(fake):
        dense = retriever.retrieve("UDP 4500 ports", k=2, mode="dense")
        hybrid = retriever.retrieve("UDP 4500 ports", k=2, mode="hybrid")
        return chunk_ids(dense), chunk_ids(hybrid)

    dense, hybrid = with_fake_store(run)
    return dense == ["c1", "c2"] and hybrid[0] == "c4" and "c4" in hybrid and len(hybrid) == 2


def case_dense_mode_is_unchanged():
    def run(fake):
        return retriever.retrieve("UDP 4500 ports", k=2, mode="dense")

    results = with_fake_store(run)
    return chunk_ids(results) == ["c1", "c2"] and [r["distance"] for r in results] == [0.1, 0.2]


def case_filters_reach_both_searches():
    flt = {"source": "guide.md"}

    def run(fake):
        retriever.retrieve("error 809", k=2, filters=flt, mode="hybrid")
        return fake.seen

    seen = with_fake_store(run)
    return seen.get("dense_filter") == flt and seen.get("get_where") == flt


def case_evidence_shape_is_the_same_for_keyword_only_hits():
    def run(fake):
        return retriever.retrieve("UDP 4500 ports", k=4, mode="hybrid")

    results = with_fake_store(run)
    by_id = dict(zip(chunk_ids(results), results))
    return (
        set(by_id["c4"].keys()) == set(by_id["c1"].keys())
        and isinstance(by_id["c1"]["distance"], float)
        and by_id["c4"]["distance"] == 0.4
        and all(r["source"] == "guide.md" for r in results)
    )


def case_keyword_only_hit_has_no_distance():
    def run(fake):
        return retriever.retrieve("UDP 4500 ports", k=2, mode="hybrid")

    original = retriever.RETRIEVAL_POOL
    retriever.RETRIEVAL_POOL = 2
    try:
        results = with_fake_store(run)
    finally:
        retriever.RETRIEVAL_POOL = original
    by_id = dict(zip(chunk_ids(results), results))
    return "c4" in by_id and by_id["c4"]["distance"] is None


def case_stopword_only_query_falls_back_to_dense():
    def run(fake):
        return retriever.retrieve("what is the", k=3, mode="hybrid")

    return chunk_ids(with_fake_store(run)) == ["c1", "c2", "c3"]


def case_unknown_mode_is_refused():
    try:
        with_fake_store(lambda fake: retriever.retrieve("x", mode="fuzzy"))
    except ValueError as exc:
        return "fuzzy" in str(exc)
    return False


CASES = [
    ("Tokenizer keeps error codes and document ids", case_tokenizer_keeps_codes_and_ids),
    ("BM25 favours rare terms and shorter chunks", case_bm25_rare_terms_and_length),
    ("Fusion rewards agreement and breaks ties stably", case_fusion_rewards_agreement_and_is_stable),
    ("A keyword-only hit is pulled into the top results", case_keyword_hit_is_pulled_into_top_k),
    ("Dense mode behaves exactly as before", case_dense_mode_is_unchanged),
    ("Filters reach both the dense and the keyword search", case_filters_reach_both_searches),
    ("Evidence has the same shape for every hit", case_evidence_shape_is_the_same_for_keyword_only_hits),
    ("A keyword-only hit reports distance None", case_keyword_only_hit_has_no_distance),
    ("A query of only filler words falls back to dense order", case_stopword_only_query_falls_back_to_dense),
    ("An unknown retrieval mode is refused", case_unknown_mode_is_refused),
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
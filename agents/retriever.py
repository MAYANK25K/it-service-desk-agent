from functools import lru_cache
from typing import Optional

from langchain_core.documents import Document

from agents.bm25 import BM25, tokenize
from agents.config import RETRIEVAL_MODE, RETRIEVAL_POOL, RETRIEVAL_TOP_K
from agents.fusion import reciprocal_rank_fusion
from agents.vectorstore import get_vector_store


@lru_cache(maxsize=1)
def _store():
    return get_vector_store()


def knowledge_base_is_empty() -> bool:
    return not _store().get(limit=1)["ids"]


def build_filter(
    doc_type: Optional[str] = None, source: Optional[str] = None
) -> Optional[dict]:
    conditions = []
    if doc_type:
        conditions.append({"doc_type": doc_type})
    if source:
        conditions.append({"source": source})
    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


def to_evidence(doc: Document, distance: Optional[float]) -> dict:
    meta = doc.metadata
    return {
        "content": doc.page_content,
        "source": meta.get("source", "unknown"),
        "doc_id": meta.get("doc_id", ""),
        "doc_type": meta.get("doc_type", ""),
        "section": meta.get("subsection") or meta.get("section", ""),
        "section_ref": meta.get("section_ref", ""),
        "distance": None if distance is None else float(distance),
    }


def dense_search(
    query: str, k: int, filters: Optional[dict]
) -> list[tuple[Document, float]]:
    return _store().similarity_search_with_score(query, k=k, filter=filters)


def keyword_search(query: str, k: int, filters: Optional[dict]) -> list[Document]:
    terms = tokenize(query)
    if not terms:
        return []
    data = _store().get(where=filters, include=["documents", "metadatas"])
    documents = [
        Document(page_content=text, metadata=meta or {})
        for text, meta in zip(data["documents"], data["metadatas"])
    ]
    if not documents:
        return []
    scores = BM25([tokenize(d.page_content) for d in documents]).scores(terms)
    ranked = sorted(range(len(documents)), key=lambda i: -scores[i])
    return [documents[i] for i in ranked[:k] if scores[i] > 0]


def retrieve(
    query: str,
    k: int = RETRIEVAL_TOP_K,
    filters: Optional[dict] = None,
    mode: Optional[str] = None,
) -> list[dict]:
    mode = mode or RETRIEVAL_MODE
    if mode == "dense":
        return [to_evidence(doc, d) for doc, d in dense_search(query, k, filters)]
    if mode != "hybrid":
        raise ValueError(f"Unknown retrieval mode: {mode!r} (use 'dense' or 'hybrid')")

    pool = max(k, RETRIEVAL_POOL)
    dense = dense_search(query, pool, filters)
    keyword = keyword_search(query, pool, filters)

    docs: dict[str, Document] = {}
    distances: dict[str, float] = {}
    for doc, distance in dense:
        key = doc.metadata["chunk_id"]
        docs[key] = doc
        distances[key] = distance
    for doc in keyword:
        docs.setdefault(doc.metadata["chunk_id"], doc)

    fused = reciprocal_rank_fusion(
        [
            [doc.metadata["chunk_id"] for doc, _ in dense],
            [doc.metadata["chunk_id"] for doc in keyword],
        ]
    )
    return [to_evidence(docs[key], distances.get(key)) for key, _ in fused[:k]]
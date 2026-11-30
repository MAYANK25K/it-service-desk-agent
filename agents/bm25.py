import math
import re
from collections import Counter

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "how", "in", "is", "it", "of", "on", "or", "the", "to",
        "what", "when", "who", "with",
    }
)


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_PATTERN.findall(text.lower()) if t not in STOPWORDS]


class BM25:
    def __init__(self, documents: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.frequencies = [Counter(tokens) for tokens in documents]
        self.lengths = [len(tokens) for tokens in documents]
        self.average = sum(self.lengths) / len(documents) if documents else 0.0

        containing: Counter = Counter()
        for frequency in self.frequencies:
            containing.update(frequency.keys())
        total = len(documents)
        self.idf = {
            term: math.log(1 + (total - count + 0.5) / (count + 0.5))
            for term, count in containing.items()
        }

    def scores(self, query: list[str]) -> list[float]:
        results = []
        for frequency, length in zip(self.frequencies, self.lengths):
            score = 0.0
            for term in set(query):
                count = frequency.get(term, 0)
                if not count:
                    continue
                norm = count + self.k1 * (1 - self.b + self.b * length / self.average)
                score += self.idf[term] * count * (self.k1 + 1) / norm
            results.append(score)
        return results
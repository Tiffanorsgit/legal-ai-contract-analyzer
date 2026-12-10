"""Tiny retrieval layer (TF-IDF) so questions are answered only from the contract's own clauses."""
from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .clauses import Clause


class ClauseIndex:
    def __init__(self, clauses: list[Clause]):
        self.clauses = clauses
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.matrix = self.vectorizer.fit_transform([c.text for c in clauses])

    def search(self, query: str, k: int = 3) -> list[tuple[Clause, float]]:
        scores = cosine_similarity(self.vectorizer.transform([query]), self.matrix)[0]
        ranked = sorted(zip(self.clauses, scores), key=lambda x: -x[1])
        return [(c, float(s)) for c, s in ranked[:k] if s > 0]

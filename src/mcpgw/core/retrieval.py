"""Tool retrieval: put the few tools a request needs in front of the model, not all of them.

Every tool definition in the prompt costs tokens on every turn and gives the model another
wrong option. The retriever indexes each tool's name, description and example requests (the
contribution template makes teams write examples) and returns the best matches above a
relative cut, between ``min_tools`` and ``max_tools``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer

from mcpgw.core.catalog import ToolCard


@dataclass(frozen=True)
class Hit:
    tool: str
    score: float


class ToolRetriever:
    def __init__(self, cards: list[ToolCard], max_tools: int = 5, min_tools: int = 2, relative_cut: float = 0.55,
                 identifiers: dict[str, str] | None = None, identifier_boost: float = 0.0):
        self.cards = list(cards)
        self.identifiers = {k: re.compile(v) for k, v in (identifiers or {}).items()}
        self.boost = identifier_boost
        self.takes = {k: np.array([k in c.args for c in self.cards], dtype=bool) for k in self.identifiers}
        self.ids = [c.id for c in self.cards]
        self.max_tools, self.min_tools, self.relative_cut = max_tools, min_tools, relative_cut
        if not self.cards:
            return
        texts = [c.search_text for c in self.cards]
        self.word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.matrix = hstack([self.word.fit_transform(texts), 0.6 * self.char.fit_transform(texts)]).tocsr()
        norms = np.sqrt(self.matrix.multiply(self.matrix).sum(axis=1)).A1
        self.norms = np.where(norms == 0, 1.0, norms)

    @classmethod
    def from_config(cls, cards: list[ToolCard], cfg: dict) -> ToolRetriever:
        r = cfg["retrieval"]
        return cls(cards, r["max_tools"], r["min_tools"], r["relative_cut"], r.get("identifiers"), r.get("identifier_boost", 0.0))

    def scores(self, queries: list[str]) -> np.ndarray:
        """Cosine similarity, queries by tools."""
        if not self.cards:
            return np.zeros((len(queries), 0))
        q = hstack([self.word.transform(queries), 0.6 * self.char.transform(queries)]).tocsr()
        qn = np.sqrt(q.multiply(q).sum(axis=1)).A1
        qn = np.where(qn == 0, 1.0, qn)
        out = (q @ self.matrix.T).toarray() / qn[:, None] / self.norms[None, :]
        if self.boost:
            for kind, pat in self.identifiers.items():
                rows = np.array([bool(pat.search(t)) for t in queries], dtype=bool)
                if rows.any() and self.takes[kind].any():
                    out[np.ix_(rows, self.takes[kind])] += self.boost
        return out

    def pick(self, row: np.ndarray, allowed: np.ndarray | None = None) -> list[Hit]:
        s = row.copy()
        if allowed is not None:
            s[~allowed] = -1
        order = np.argsort(-s)
        order = [i for i in order if s[i] > 0][: self.max_tools]
        if not order:
            return []
        top = s[order[0]]
        keep = [i for k, i in enumerate(order) if k < self.min_tools or s[i] >= self.relative_cut * top]
        return [Hit(self.ids[i], float(s[i])) for i in keep]

    def search(self, query: str, allowed: set[str] | None = None) -> list[Hit]:
        mask = None if allowed is None else np.array([i in allowed for i in self.ids], dtype=bool)
        return self.pick(self.scores([query])[0], mask)

    def top1_accuracy(self, golden: list[tuple[str, set[str]]]) -> float:
        """Share of golden queries whose best match is one of the acceptable tools."""
        if not golden or not self.cards:
            return 1.0
        s = self.scores([q for q, _ in golden])
        return float(np.mean([self.ids[int(np.argmax(row))] in ok for row, (_, ok) in zip(s, golden, strict=True)]))

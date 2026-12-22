"""Local FTS5 and optional Model2Vec search over bounded document chunks."""

from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3


def tokens(text):
    return re.findall(r"[^\W_]+", text.lower())


def chunks(text, size=1200, overlap=200):
    if not 0 <= overlap < size:
        raise ValueError("overlap must be nonnegative and smaller than the chunk size")
    for start in range(0, len(text), size - overlap):
        yield text[start:start + size]
        if start + size >= len(text):
            break


@dataclass(frozen=True)
class Document:
    id: str
    text: str
    sources: tuple[str, ...] = ()


def load_embedder(path):
    if not Path(path).is_dir():
        raise ValueError("pass the local directory containing the Model2Vec snapshot")
    from model2vec import StaticModel

    return StaticModel.from_pretrained(str(path), normalize=True)


def _unit_vectors(model, texts):
    import numpy as np

    matrix = np.asarray(model.encode(texts), dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1, norms)


class Index:
    def __init__(self, documents, model=None):
        self.rows = []
        self.model = model
        self.vectors = None
        self.db = sqlite3.connect(":memory:")
        try:
            self.db.execute("CREATE VIRTUAL TABLE chunks USING fts5(body)")
            self.add(documents)
        except Exception:
            self.db.close()
            raise

    def add(self, documents):
        rows = [
            Document(doc.id, chunk, doc.sources)
            for doc in sorted(documents, key=lambda d: (d.id, d.text, d.sources))
            for chunk in chunks(doc.text)
        ]
        if not rows:
            return
        vectors = self.vectors
        if self.model:
            added = _unit_vectors(self.model, [row.text for row in rows])
            if vectors is not None:
                import numpy as np

                added = np.concatenate((vectors, added))
            vectors = added
        self.db.executemany(
            "INSERT INTO chunks(rowid, body) VALUES (?, ?)",
            ((i, row.text) for i, row in enumerate(rows, len(self.rows) + 1)),
        )
        self.rows.extend(rows)
        self.vectors = vectors

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def query(self, text, *, mode="keyword", limit=8):
        if mode not in {"keyword", "vector", "hybrid"}:
            raise ValueError("invalid search mode")
        if mode != "keyword" and self.model is None:
            raise ValueError("vector or hybrid search requires local model files")
        if not self.rows or limit <= 0:
            return []
        keywords = sorted(set(tokens(text)))
        lexical = {}
        if mode != "vector" and keywords:
            query = " OR ".join(f'"{token}"' for token in keywords)
            hits = self.db.execute(
                "SELECT rowid, bm25(chunks) AS score FROM chunks WHERE chunks MATCH ? "
                "ORDER BY score, rowid LIMIT ?", (query, max(limit, 50)),
            ).fetchall()
            if hits:
                strongest = -hits[0][1]
                lexical = {rowid - 1: -score / strongest for rowid, score in hits}
        if mode == "keyword":
            scores = lexical
        else:
            vectors = self.vectors @ _unit_vectors(self.model, [text])[0]
            if mode == "hybrid":
                vectors *= 0.65
                for i, score in lexical.items():
                    vectors[i] += 0.35 * score
            scores = enumerate(vectors)
        if isinstance(scores, dict):
            scores = scores.items()
        results = []
        seen = set()
        for index, score in sorted(scores, key=lambda pair: (-pair[1], pair[0])):
            row = self.rows[index]
            if row.id not in seen:
                seen.add(row.id)
                results.append((row, float(score)))
            if len(results) == limit:
                break
        return results


@dataclass(frozen=True)
class Lesson:
    id: str
    text: str
    triggers: tuple[str, ...] = ()
    approved: bool = False


def match_lessons(query, lessons, model, *, cutoff=0.45, limit=5):
    rows = [(lesson, fragment) for lesson in lessons if lesson.approved
            for fragment in (lesson.text, *lesson.triggers)]
    if not rows or limit <= 0:
        return []
    keywords = set(tokens(query))
    vectors = _unit_vectors(model, [query, *(fragment for _, fragment in rows)])
    similarities = vectors[1:] @ vectors[0]
    ranks = {}
    for i, (lesson, fragment) in enumerate(rows):
        words = set(tokens(fragment))
        overlap = len(keywords & words) / len(keywords | words) if keywords or words else 0
        score = 0.75 * float(similarities[i]) + 0.25 * overlap
        ranks[lesson] = max(ranks.get(lesson, float("-inf")), score)
    return sorted(((row, score) for row, score in ranks.items() if score >= cutoff),
                  key=lambda pair: (-pair[1], pair[0].id))[:limit]

import math
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np
from sqlalchemy import case, select

from ...extensions import db
from ...models.document import Chunk
from .embeddings import get_embeddings

STOPWORDS = set(
    "a an and are as at be by can could did do does for from how i in is it may might of on or the their "
    "this to was were what when where which who why will with would you your".split()
)
TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)
VECTOR_WEIGHT = 0.7
LEXICAL_WEIGHT = 1.0 - VECTOR_WEIGHT


@dataclass
class Passage:
    index: int  # 1-based, matches the [n] citations in the answer
    page: int
    text: str
    score: float  # hybrid vector and keyword relevance, higher is closer


def _terms(text: str) -> list[str]:
    return [term for term in TOKEN_RE.findall(text.lower()) if len(term) > 1 and term not in STOPWORDS]


def _candidate_chunks(user_id: int, document_id: int, query_vec: list[float], terms: list[str], k: int):
    scope = (Chunk.user_id == user_id, Chunk.document_id == document_id)
    if db.session.get_bind().dialect.name != "postgresql":
        return db.session.scalars(select(Chunk).where(*scope)).all()

    # Union a wider vector shortlist with an exact term shortlist. This keeps Postgres
    # retrieval bounded while allowing exact names, dates, and rule wording to surface.
    limit = min(max(k * 8, 40), 160)
    distance = Chunk.embedding.cosine_distance(query_vec)
    candidates = {
        chunk.id: chunk
        for chunk in db.session.scalars(
            select(Chunk).where(*scope).order_by(distance).limit(limit)
        )
    }
    if terms:
        lexical_match_count = sum(
            (case((Chunk.content.ilike(f"%{term}%"), 1), else_=0) for term in set(terms)),
            start=0,
        )
        for chunk in db.session.scalars(
            select(Chunk)
            .where(*scope)
            .order_by(lexical_match_count.desc(), Chunk.position.asc())
            .limit(limit)
        ):
            candidates[chunk.id] = chunk
    return list(candidates.values())


def _bm25_scores(terms: list[str], chunks: list[Chunk]) -> tuple[list[float], list[float]]:
    if not terms or not chunks:
        return [0.0] * len(chunks), [0.0] * len(chunks)

    tokenized = [_terms(chunk.content) for chunk in chunks]
    query_terms = set(terms)
    document_frequency = Counter(term for tokens in tokenized for term in query_terms.intersection(tokens))
    average_length = sum(map(len, tokenized)) / len(tokenized) or 1.0
    raw_scores = []
    coverages = []

    for tokens in tokenized:
        frequencies = Counter(tokens)
        score = 0.0
        for term in query_terms:
            frequency = frequencies[term]
            if not frequency:
                continue
            df = document_frequency[term]
            inverse_frequency = math.log(1.0 + (len(chunks) - df + 0.5) / (df + 0.5))
            denominator = frequency + 1.2 * (0.25 + 0.75 * len(tokens) / average_length)
            score += inverse_frequency * frequency * 2.2 / denominator
        raw_scores.append(score)
        coverages.append(len(query_terms.intersection(frequencies)) / len(query_terms))

    maximum = max(raw_scores, default=0.0) or 1.0
    normalized = [score / maximum for score in raw_scores]
    return raw_scores, [0.65 * coverage + 0.35 * score for coverage, score in zip(coverages, normalized)]


def search(user_id: int, document_id: int, query: str, k: int) -> list[Passage]:
    """Hybrid search over one user's single document, with ownership filters on every query."""
    embeddings = get_embeddings()
    query_vec = embeddings.embed_query(query)
    terms = _terms(query)
    chunks = _candidate_chunks(user_id, document_id, query_vec, terms, k)
    if not chunks:
        return []

    query_array = np.asarray(query_vec, dtype=float)
    cosine_scores = []
    for chunk in chunks:
        vector = np.asarray(chunk.embedding, dtype=float)
        denominator = np.linalg.norm(query_array) * np.linalg.norm(vector)
        cosine_scores.append(float(query_array @ vector / denominator) if denominator else 0.0)

    _, lexical_scores = _bm25_scores(terms, chunks)
    scored = [
        (chunk, VECTOR_WEIGHT * max(0.0, cosine) + LEXICAL_WEIGHT * lexical)
        for chunk, cosine, lexical in zip(chunks, cosine_scores, lexical_scores, strict=True)
    ]
    scored.sort(key=lambda pair: (pair[1], pair[0].position), reverse=True)
    return [
        Passage(index, chunk.page, chunk.content, round(score, 4))
        for index, (chunk, score) in enumerate(scored[:k], start=1)
    ]

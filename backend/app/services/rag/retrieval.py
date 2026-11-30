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
VECTOR_WEIGHT = 0.65
LEXICAL_WEIGHT = 1.0 - VECTOR_WEIGHT

# Small, domain-specific expansion helps natural CV questions match terse headings and resume wording.
CV_ALIASES = {
    "experience": {"work", "employment", "career", "professional", "roles", "positions"},
    "work": {"experience", "employment", "career", "professional"},
    "employment": {"experience", "work", "career", "positions"},
    "education": {"academic", "degree", "university", "studies", "qualification"},
    "degree": {"education", "academic", "university", "qualification"},
    "skills": {"technologies", "technical", "competencies", "stack", "proficiencies"},
    "technology": {"technologies", "technical", "skills", "stack"},
    "project": {"projects", "portfolio", "built", "developed"},
    "certification": {"certifications", "certificate", "licensed"},
    "language": {"languages", "fluent", "proficiency"},
    "achievement": {"achievements", "results", "impact", "accomplishments"},
    "duration": {"years", "months", "since", "present", "current"},
    "salary": {"compensation", "pay", "rate"},
}


@dataclass
class Passage:
    index: int
    page: int
    text: str
    score: float


def _terms(text: str) -> list[str]:
    return [term for term in TOKEN_RE.findall(text.lower()) if len(term) > 1 and term not in STOPWORDS]


def _expand_terms(terms: list[str], is_cv: bool) -> list[str]:
    expanded = set(terms)
    if is_cv:
        for term in terms:
            expanded.update(CV_ALIASES.get(term, ()))
        # CV dates are often written as ranges rather than as "years of experience".
        if {"year", "years", "experience", "duration"}.intersection(terms):
            expanded.update({"present", "current", "since", "2020", "2021", "2022", "2023", "2024", "2025", "2026"})
    return sorted(expanded)


def _candidate_chunks(user_id: int, document_id: int, query_vec: list[float], terms: list[str], k: int):
    scope = (Chunk.user_id == user_id, Chunk.document_id == document_id)
    if db.session.get_bind().dialect.name != "postgresql":
        return db.session.scalars(select(Chunk).where(*scope)).all()

    limit = min(max(k * 8, 40), 160)
    distance = Chunk.embedding.cosine_distance(query_vec)
    candidates = {
        chunk.id: chunk
        for chunk in db.session.scalars(select(Chunk).where(*scope).order_by(distance).limit(limit))
    }
    if terms:
        lexical_match_count = sum(
            (case((Chunk.content.ilike(f"%{term}%"), 1), else_=0) for term in set(terms)),
            start=0,
        )
        for chunk in db.session.scalars(
            select(Chunk).where(*scope).order_by(lexical_match_count.desc(), Chunk.position.asc()).limit(limit)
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
    return raw_scores, [0.65 * coverage + 0.35 * score for coverage, score in zip(coverages, normalized, strict=True)]


def search(user_id: int, document_id: int, query: str, k: int) -> list[Passage]:
    """Hybrid search scoped to one user's document, with CV vocabulary expansion."""
    embeddings = get_embeddings()
    query_vec = embeddings.embed_query(query)
    terms = _terms(query)
    chunks = _candidate_chunks(user_id, document_id, query_vec, terms, k)
    if not chunks:
        return []

    is_cv = sum("Document type: CV" in chunk.content for chunk in chunks) >= max(1, len(chunks) // 3)
    expanded_terms = _expand_terms(terms, is_cv)
    # Run lexical scoring over expanded terms while retaining the original semantic query vector.
    _, lexical_scores = _bm25_scores(expanded_terms, chunks)
    query_array = np.asarray(query_vec, dtype=float)
    scored = []
    for chunk, lexical in zip(chunks, lexical_scores, strict=True):
        vector = np.asarray(chunk.embedding, dtype=float)
        denominator = np.linalg.norm(query_array) * np.linalg.norm(vector)
        cosine = float(query_array @ vector / denominator) if denominator else 0.0
        phrase_bonus = 0.08 if len(query.strip()) > 3 and query.lower() in chunk.content.lower() else 0.0
        scored.append((chunk, VECTOR_WEIGHT * max(0.0, cosine) + LEXICAL_WEIGHT * lexical + phrase_bonus))
    scored.sort(key=lambda pair: (pair[1], -pair[0].position), reverse=True)

    # Reserve two slots for neighboring CV passages so role dates and bullet details stay together.
    selected = scored[: max(1, k - 2) if is_cv and k > 2 else k]
    if is_cv and selected:
        selected_ids = {chunk.id for chunk, _ in selected}
        selected_positions = {chunk.position for chunk, _ in selected}
        neighbors = [
            (chunk, score * 0.92)
            for chunk, score in scored
            if chunk.position in {position - 1 for position in selected_positions} | {position + 1 for position in selected_positions}
            and chunk.id not in selected_ids
        ]
        selected.extend(neighbors[: max(0, min(2, k - len(selected)))])
        selected.sort(key=lambda pair: (pair[1], -pair[0].position), reverse=True)

    return [
        Passage(index, chunk.page, chunk.content, round(score, 4))
        for index, (chunk, score) in enumerate(selected[:k], start=1)
    ]

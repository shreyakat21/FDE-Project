"""
Core similarity logic for the Support Ticket Similarity Assistant.

Historical tickets are embedded with TF-IDF over `subject + description`.
A new ticket is vectorized with the same fitted vocabulary and ranked
against the historical set by cosine similarity. TF-IDF (rather than the
raw keyword-overlap in starter_kit/ticket_utils.py) down-weights terms
that are common across the whole corpus (e.g. "customer", "dashboard")
so matches are driven by the words that actually distinguish one ticket
from another.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

sys.path.insert(0, str(Path(__file__).parent / "starter_kit"))
from ticket_utils import load_tickets  # noqa: E402

DEFAULT_NO_MATCH_THRESHOLD = 0.45


@dataclass
class Match:
    ticket: dict
    score: float


def _ticket_text(ticket: dict) -> str:
    return f"{ticket.get('subject', '')} {ticket.get('description', '')}"


class TicketMatcher:
    """Fits a TF-IDF space over historical tickets and ranks new ones against it."""

    def __init__(self, historical_tickets: list[dict]):
        self.historical_tickets = historical_tickets
        self._vectorizer = TfidfVectorizer(stop_words="english")
        corpus = [_ticket_text(t) for t in historical_tickets]
        self._matrix = self._vectorizer.fit_transform(corpus)

    @classmethod
    def from_file(cls, path: str) -> "TicketMatcher":
        return cls(load_tickets(path))

    def find_similar(
        self,
        new_ticket: dict,
        top_n: int = 3,
        no_match_threshold: float = DEFAULT_NO_MATCH_THRESHOLD,
    ) -> list[Match]:
        """Return up to top_n historical matches, filtering out weak ones.

        A ticket whose best score is below no_match_threshold is treated as
        having no strong historical precedent; we still return it (callers
        can decide how to present a weak best-guess) but every returned
        match carries its real score so the caller can apply the cutoff.
        """
        query_vec = self._vectorizer.transform([_ticket_text(new_ticket)])
        scores = cosine_similarity(query_vec, self._matrix)[0]

        ranked = sorted(
            zip(self.historical_tickets, scores), key=lambda pair: pair[1], reverse=True
        )
        return [Match(ticket=t, score=float(s)) for t, s in ranked[:top_n]]

    def has_strong_match(
        self, matches: list[Match], no_match_threshold: float = DEFAULT_NO_MATCH_THRESHOLD
    ) -> bool:
        return bool(matches) and matches[0].score >= no_match_threshold

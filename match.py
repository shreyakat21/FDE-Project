"""
CLI entry point for the Support Ticket Similarity Assistant.

Usage:
    python match.py starter_kit/data/new_tickets_example.json
    python match.py starter_kit/data/new_tickets_example.json --summarize
    python match.py starter_kit/data/new_tickets_example.json --top-n 5 --threshold 0.3

Every new ticket processed is appended to the historical dataset (as an open,
unresolved ticket) so it's part of the searchable history from then on. Pass
--no-save to skip this, e.g. when re-running the bundled example file for a demo.
"""
from __future__ import annotations

import argparse
import json

from summarizer import summarize
from ticket_matcher import DEFAULT_NO_MATCH_THRESHOLD, Match, TicketMatcher
from ticket_store import append_new_ticket


def load_new_tickets(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("new_tickets", data.get("tickets", []))


def print_match(match: Match, rank: int, do_summarize: bool) -> None:
    t = match.ticket
    print(f"  #{rank}  [{match.score * 100:.0f}%]  {t['ticket_id']}  {t['subject']}")
    print(f"        category: {t.get('category', '—')}   tags: {', '.join(t.get('tags', []))}")

    summary = summarize(t) if do_summarize else None
    if summary:
        print(f"        resolution (AI summary): {summary}")
    else:
        print(f"        resolution: {t.get('resolution_notes', '(none on file)')}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Find similar past support tickets for a new ticket.")
    parser.add_argument("new_tickets_path", help="Path to a JSON file of new ticket(s), e.g. starter_kit/data/new_tickets_example.json")
    parser.add_argument("--historical", default="starter_kit/data/tickets.json", help="Path to the historical ticket dataset.")
    parser.add_argument("--top-n", type=int, default=3, help="Number of candidate matches to show.")
    parser.add_argument("--threshold", type=float, default=DEFAULT_NO_MATCH_THRESHOLD, help="Minimum cosine similarity to call something a 'strong' match.")
    parser.add_argument("--summarize", action="store_true", help="Use an LLM to condense each matched resolution into one line (requires ANTHROPIC_API_KEY).")
    parser.add_argument("--no-save", action="store_true", help="Don't persist processed tickets into the historical dataset.")
    args = parser.parse_args()

    matcher = TicketMatcher.from_file(args.historical)
    new_tickets = load_new_tickets(args.new_tickets_path)

    for new_ticket in new_tickets:
        print("=" * 72)
        print(f"NEW TICKET  {new_ticket.get('ticket_id', '?')}: {new_ticket['subject']}")
        print(f"  {new_ticket.get('description', '')}")
        print()

        matches = matcher.find_similar(new_ticket, top_n=args.top_n, no_match_threshold=args.threshold)

        if not matcher.has_strong_match(matches, args.threshold):
            print("  No strong historical match found (best score below threshold).")
            print("  Closest candidates on file, shown for reference only:\n")
        else:
            print("  Similar past tickets:\n")

        for rank, match in enumerate(matches, start=1):
            print_match(match, rank, args.summarize)

        if not args.no_save:
            stored = append_new_ticket(new_ticket, args.historical)
            print(f"  Saved as {stored['ticket_id']} in the historical dataset (status: open).\n")

    print("=" * 72)


if __name__ == "__main__":
    main()

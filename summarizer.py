"""
Optional bonus: one-line LLM summary of a matched ticket's resolution.

Purely additive — if the `anthropic` package isn't installed or no API key
is configured, summarize() returns None and the caller falls back to
showing the raw resolution_notes. Nothing else in the app depends on this.
"""
from __future__ import annotations

import os

_PROMPT_TEMPLATE = (
    "In one short sentence (under 20 words), state how this past support "
    "ticket was resolved, written for a support agent skimming a list of "
    "candidate matches. No preamble, just the sentence.\n\n"
    "Subject: {subject}\nResolution notes: {resolution_notes}"
)


def summarize(ticket: dict) -> str | None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None

    try:
        import anthropic
    except ImportError:
        return None

    resolution_notes = ticket.get("resolution_notes")
    if not resolution_notes:
        return None

    try:
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=60,
            messages=[
                {
                    "role": "user",
                    "content": _PROMPT_TEMPLATE.format(
                        subject=ticket.get("subject", ""),
                        resolution_notes=resolution_notes,
                    ),
                }
            ],
        )
        return response.content[0].text.strip()
    except Exception:
        # Bonus feature only -- any API/network failure degrades to the
        # raw resolution_notes rather than breaking the core flow.
        return None

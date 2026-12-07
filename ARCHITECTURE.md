# Architecture

A technical companion to [`SOLUTION_DESIGN.md`](SOLUTION_DESIGN.md): that document explains *why*
this approach was chosen over the alternatives; this one shows *how* it's actually built — the
components, data flow, and the two deployment topologies. Supplementary, like
[`REQUIREMENTS.md`](REQUIREMENTS.md) — not one of the case study's required deliverables.

## System overview

```
                         ┌─────────────────────────┐
                         │  starter_kit/data/*.json │   seed data (40 tickets)
                         └───────────┬─────────────┘
                                     │ load
                                     ▼
                      ┌──────────────────────────────┐
  new ticket  ───────▶ │        ticket_matcher.py      │ ──────▶ ranked matches + scores
 (subject +            │  TfidfVectorizer → cosine sim │
  description)         └──────────────┬───────────────┘
                                     │ (after results shown)
                                     ▼
                         ┌──────────────────────────┐
                         │      ticket_store.py       │   appends new ticket as
                         │  (writes tickets.json)     │   an "open" historical entry
                         └──────────────────────────┘
```

Two front ends call the same `ticket_matcher.py` / `ticket_store.py`:

```
match.py (CLI) ──┐
                 ├──▶ ticket_matcher.py ──▶ ticket_store.py
dashboard.py ────┘      (shared logic)
(Streamlit UI)
```

A third, independent front end exists for GitHub Pages, since that host can't run Python at all
(see "Deployment topologies" below) — it's a hand-ported equivalent, not a shared codebase:

```
docs/index.html + app.js ──▶ docs/matcher.js ──▶ docs/ticketStore.js (localStorage)
                                 (JS port of ticket_matcher.py's logic)
```

## Components

| File | Responsibility |
|---|---|
| `ticket_matcher.py` | Core matching logic: fits a `TfidfVectorizer` over historical tickets' `subject + description`, ranks a new ticket against them by cosine similarity, applies the no-match threshold. The one source of truth for matching in the Python stack. |
| `ticket_store.py` | Persistence: appends a processed ticket to `starter_kit/data/tickets.json` as an open/unresolved entry, generating the next sequential `ticket_id`. |
| `match.py` | CLI entry point. Loads a JSON file of new tickets, runs each through `ticket_matcher`, prints ranked results, calls `ticket_store` to persist (unless `--no-save`). Also wires in the optional `summarizer.py`. |
| `summarizer.py` | Optional: calls the Anthropic API to condense a matched resolution into one line. No-ops (falls back to plain text) with no API key or package — never required for the core flow. |
| `dashboard.py` | Streamlit UI over the same `ticket_matcher`/`ticket_store`. Adds sliders for top-N and threshold, an example-ticket picker, and a "Clear"-equivalent via cache invalidation. |
| `docs/matcher.js` | JavaScript reimplementation of `ticket_matcher.py`'s TF-IDF + cosine-similarity logic, for the GitHub Pages static build. Same IDF formula (smoothed), same English stopword list, same L2-normalized cosine similarity. Verified to produce identical scores to the Python version on the example tickets. |
| `docs/ticketStore.js` | `localStorage`-backed equivalent of `ticket_store.py` — per-browser persistence, since a static page has no server to write a shared file to. |
| `docs/app.js` | Wires `matcher.js` / `ticketStore.js` to `index.html`, handles the example-ticket dropdown, sliders, and rendering results. |

## Data model

A ticket (historical or newly submitted) is a flat JSON object:

```json
{
  "ticket_id": "T-1001",
  "category": "auth",
  "subject": "Unable to log in after password reset",
  "description": "...",
  "resolution_notes": "...",
  "tags": ["login", "password-reset", "email"],
  "created_at": "2025-10-03",
  "status": "resolved"
}
```

A newly submitted ticket only ever supplies `subject` and `description` — every other field is
either absent (status `"open"`, `resolution_notes` `""`, `tags` `[]`) or auto-generated
(`ticket_id`, `created_at`) by `ticket_store.py` / `ticketStore.js` at save time. This matters for
matching: the vectorizer only ever operates on `subject + description`, so a ticket missing
`category`/`tags` (true of every brand-new ticket) is still fully matchable.

## Request flow (a single "find similar tickets" call)

1. Caller (CLI arg or dashboard form submit) provides `{subject, description}`.
2. `TicketMatcher.find_similar()`:
   a. Vectorizes the new ticket's text using the vocabulary/IDF already fit on the historical set.
   b. Computes cosine similarity against every historical ticket's vector.
   c. Sorts descending, takes the top N.
3. `TicketMatcher.has_strong_match()` checks the top score against the threshold (default 0.45);
   caller uses this to decide whether to show a "no strong match" banner.
4. Caller renders the ranked matches (score as %, category/tags, resolution notes).
5. Caller appends the new ticket to the store (`ticket_store.append_new_ticket` /
   `ticketStore.js`'s `appendNewTicket`) as an open ticket — this is a *separate* step from
   matching, not part of `TicketMatcher`, since whether to persist is a caller decision (the CLI's
   `--no-save` flag skips it).
6. On the next call, the matcher is refit from the updated historical set, so the just-saved
   ticket is now a candidate match too.

## Deployment topologies

This project runs in three different configurations, with two genuinely different implementations
behind them:

| | Local CLI/dashboard | Streamlit Community Cloud | GitHub Pages |
|---|---|---|---|
| Code | `match.py` / `dashboard.py` (Python) | same Python code, hosted | `docs/` (vanilla JS, independent) |
| Compute | Your machine | Streamlit's container | Visitor's own browser |
| Persistence | `starter_kit/data/tickets.json` on disk | same file, inside the container (resets on restart) | `localStorage`, per-browser |
| Needs installing | Python + `pip install -r requirements.txt` | Nothing (hosted) | Nothing (hosted) |
| Why it exists | Primary dev/test environment; most faithful to "the real app" | A link anyone can open with no local setup, running the actual Python app | GitHub Pages literally can't execute Python — this is what makes "hosted on GitHub Pages" possible at all |

The GitHub Pages version is **not** the canonical implementation — `ticket_matcher.py` is. It's a
verified-equivalent port that exists because of a hosting constraint, not a rewrite that happened
to also run server-side. See `SOLUTION_DESIGN.md`'s trade-offs table for why this, rather than
either skipping a GitHub Pages link entirely or rewriting the whole app in JavaScript.

## Extension points (where future work would plug in)

- **Incremental indexing**: `TicketMatcher._fit()` (and its JS equivalent) refits the whole
  TF-IDF vocabulary on every load. A true incremental index would update in place as
  `ticket_store.append_new_ticket()` is called, instead of waiting for the next full reload.
- **Resolution write-back**: there's no code path today for turning an "open" ticket's
  `resolution_notes` from `""` into real text once an agent resolves it — `ticket_store.py`
  would need an `update_ticket()` alongside `append_new_ticket()`.
- **Dedup before persisting**: `ticket_store.append_new_ticket()` would be the place to check the
  new ticket's top similarity score before appending, and skip (or flag) near-duplicates.
- **Real ticketing-system integration**: `load_tickets()` / `append_new_ticket()` are the two
  functions that would be swapped for API calls to Zendesk/Intercom/etc. — everything upstream
  (`TicketMatcher`) is storage-agnostic already, since it only ever receives a list of ticket
  dicts.

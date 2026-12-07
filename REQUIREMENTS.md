# Requirements

This formalizes what [`case-study-brief.md`](case-study-brief.md) actually asked for into
explicit requirements, plus the requirements implied by the assumptions documented in
[`SOLUTION_DESIGN.md`](SOLUTION_DESIGN.md). It's a supplementary document, not one of the case
study's required deliverables (those are `SOLUTION_DESIGN.md`, the implementation, and
`README.md`) — written to make the spec this build was actually held to explicit and traceable.

## Source

Jamie Chen (VP of Customer Success, Solari Analytics), paraphrased from the kickoff-call ask in
`case-study-brief.md`: *"when a new ticket comes in, show the agent similar past tickets and how
they were resolved."* Everything below either comes directly from that ask or is an assumption
documented in `SOLUTION_DESIGN.md` to fill a gap the ask left open.

## Functional requirements

| ID | Requirement | Source | Implemented in | Status |
|---|---|---|---|---|
| FR1 | Given a new ticket (subject + description only — no category/tags required), return the most similar historical tickets. | Jamie's ask | `ticket_matcher.py` (`findSimilar`) | Done |
| FR2 | Each returned match must show how that historical ticket was resolved, not just that it's similar. | Jamie's ask ("...and how they were resolved") | `resolution_notes` field, surfaced in CLI/dashboard output | Done |
| FR3 | Matches must be ranked by similarity, most similar first. | Implied by "similar past tickets" | `ticket_matcher.py` (sorts by cosine similarity) | Done |
| FR4 | When no historical ticket is a good match, say so explicitly rather than returning weak matches as if they were confident answers. | Assumption (SOLUTION_DESIGN.md) — the brief's own Snowflake example ticket is built to test this | `no_match_threshold` + `has_strong_match()` | Done |
| FR5 | Support processing one ticket interactively, and batch-processing many. | Not explicit in the ask; added for usability (one agent working one ticket vs. testing/scripting) | Dashboard (interactive) + CLI (batch via JSON file) | Done |
| FR6 | A processed ticket is retained so future tickets can match against it, not discarded after one query. | Assumption (SOLUTION_DESIGN.md) — "the assistant's corpus grows with use" | `ticket_store.py` / `ticketStore.js` | Done |
| FR7 *(optional)* | Offer an AI-generated one-line summary of a matched resolution. | Explicitly optional bonus track in the brief | `summarizer.py`, `--summarize` flag | Done, CLI-only, opt-in |

## Non-functional requirements

| ID | Requirement | Source | Notes |
|---|---|---|---|
| NFR1 — Response time | Matching must feel instant to an agent mid-ticket: sub-second to a couple seconds. | Assumption — the brief doesn't state a number, but "an agent is looking at this live" implies it | TF-IDF/cosine lookup is in-memory and millisecond-scale at this data volume. |
| NFR2 — Scale | Must not require re-architecting for Jamie's "ticket volume will grow a lot" — assumed concretely as ~10k–50k historical tickets, not 150/day forever. | Assumption (SOLUTION_DESIGN.md) | In-memory TF-IDF comfortably covers this; re-evaluate past it. |
| NFR3 — Explainability | An agent (or Jamie) should be able to understand *why* a match was suggested, not treat it as a black box. | Judgment call, reinforced by "we don't necessarily need anything fancy with AI" | Favored TF-IDF over embeddings partly for this reason — see `SOLUTION_DESIGN.md`. |
| NFR4 — No required external dependency for the core flow | The required "show similar tickets" flow must work with no paid/external API. | Explicit in the brief: AI is optional, "never penalized if skipped" | Core matching has zero network calls; `--summarize` is the only thing that calls out, and it's opt-in. |
| NFR5 — Easy to run | A reviewer should be able to run this with minimal setup. | Implied by "working implementation" being a required deliverable that gets demoed live | Three ways to run it, in increasing order of setup — see `README.md`. |
| NFR6 — No local setup required to view a demo | A reviewer should be able to see it working without installing anything. | Not asked for explicitly; added so the live session doesn't depend on a successful local setup | Hosted static version (GitHub Pages) needs literally nothing installed. |

## Explicitly out of scope

These were considered and deliberately excluded — see `SOLUTION_DESIGN.md`'s trade-offs section
for the reasoning behind each:

- Real ticketing-system integration (Zendesk/Intercom/etc.) — reads flat JSON files instead.
- Historical data cleaning/deduplication — the brief states the seed data is already clean.
- Multi-language support — English-only.
- Authentication, multi-user accounts, or access control.
- Real-time/streaming ticket ingestion.
- Formal precision/recall evaluation — no labeled "true duplicate" dataset was provided; matching
  quality was judged by inspection against the 4 example tickets instead.
- A shared, concurrent-write-safe database — the "database" is a flat JSON file (Python version)
  or `localStorage` (static version), sufficient at this scale but not production-grade.

## Traceability note

Every row above links to `SOLUTION_DESIGN.md` for the *why* behind the decision and to
`ARCHITECTURE.md` for the *how* it's implemented. This file is the *what was actually required*
layer connecting the original ask to both.

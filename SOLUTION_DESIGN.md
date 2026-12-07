# Solution Design — Support Ticket Similarity Assistant

## The problem, restated

Solari's support agents each work tickets mostly in isolation. When a new ticket comes in, the
agent has no visibility into whether the same (or a very similar) problem has already been
solved — so they either re-derive a fix from scratch or, worse, give a customer a different
answer than another customer already received for the same underlying issue. Jamie wants a tool
that, given a new ticket, surfaces the most similar *past* tickets and how each was resolved, so
the agent can reuse a known-good answer instead of guessing. Ticket volume is expected to grow
meaningfully over the next year, so whatever we build shouldn't be something we have to rethink
at 5-10x today's volume.

## Assumptions

Jamie's ask left several things open. Here's what I assumed, and why:

- **"Similar" means similar *problem*, not similar *resolution*.** I match on each ticket's
  `subject + description` (the thing the customer is reporting), not on `resolution_notes`. An
  agent needs to find tickets with the same underlying issue before they know what the
  resolution even is — matching on resolution text would require already knowing the answer.
- **Response time needs to feel instant.** An agent is looking at this while on a live ticket, so
  I assumed sub-second retrieval is a hard requirement, not a nice-to-have. This ruled out
  anything that calls an LLM on the hot path for the core matching step (only the optional
  summarizer, a non-critical enhancement, touches an API, and even that's one-ticket-at-a-time
  and skippable).
- **Historical data stays reasonably clean and in English.** The brief confirms the dataset is
  synthetic-but-clean, so I didn't build data-cleaning/dedup logic. I flag this as a real gap for
  production (see below).
- **New tickets don't come with category/tags.** The example data confirms this — only
  `subject`/`description` are reliably present on an incoming ticket. So matching can't depend on
  structured metadata as *input*; category/tags are only used for *display* once a match is
  found.
- **"A lot more volume" means design for ~10k-50k historical tickets, not 150/day forever**,
  without assuming we need a vector database or dedicated search infra on day one. This shaped
  the architecture decision below.
- **No existing ticketing-system integration.** I built this as a standalone CLI that reads JSON,
  since there's no agreed ticket-system API in scope. In a real engagement this would plug into
  Zendesk/Intercom/etc.; I call that out explicitly as the actual integration point, not something
  to fake.

## Approach

**Matching: TF-IDF + cosine similarity over `subject + description`.**

I started from the starter kit's naive keyword-overlap scorer and verified it before building on
it (per the instructions). It has a real flaw worth noting: it's unweighted keyword overlap, so
corpus-wide common words ("customer", "dashboard", "chart") score the same as the words that
actually distinguish one ticket from another, and the score is normalized only by the *new*
ticket's token count (closer to recall than to a symmetric similarity). TF-IDF fixes exactly this
by down-weighting terms that show up across many tickets and up-weighting terms specific to a
given ticket, while staying simple, explainable, and fast — no training, no external calls, no
GPU. For a corpus of synthetic support tickets with fairly explicit, non-paraphrased language,
I didn't think reaching for embeddings was justified over TF-IDF; see "AI, deliberately scoped
down" below for where I did use a model.

**No-match handling.** The brief includes one new ticket (Snowflake integration failure)
deliberately chosen to have no strong historical precedent. Rather than always forcing out a
top-3, I apply a similarity threshold (0.45, calibrated against the four example tickets — the
three genuine matches score 0.64-0.67, the deliberate non-match tops out at 0.43) below which the
tool says "no strong match" and shows the closest candidates only as low-confidence reference,
not as an implied answer. This matters operationally: a tool that confidently points an agent at
the wrong precedent is worse than one that admits it doesn't know.

**Architecture: single process, in-memory TF-IDF index, built on each run.**

```
new_ticket.json ──▶ TicketMatcher.find_similar() ──▶ ranked matches + scores
                          ▲
             fit() on startup
                          │
historical tickets.json ──
```

For ~40-50k tickets, fitting a TF-IDF matrix and doing a cosine-similarity lookup is still
millisecond-scale and comfortably fits in memory on a single machine — so I didn't add a database,
a vector store, or a service layer. That would be premature infrastructure for the stated scale
and would cost build time without adding capability the use case needs today.

**AI, deliberately scoped down.** The required similarity step doesn't need an LLM or embeddings
to work well on this dataset, and I didn't want to reach for a heavier model just to show I could.
Where I *did* add an optional AI touch: a one-line LLM summary of a matched ticket's resolution
(`--summarize` flag, uses Claude if `ANTHROPIC_API_KEY` is set), because that's a case where
natural-language condensation is genuinely the right tool — turning a multi-sentence resolution
note into a one-line "here's what fixed it" for an agent skimming three candidates. It's additive
and fails open: no key or no package installed → silently falls back to the raw resolution text.

## Trade-offs considered

| Decision | Alternative | Why I chose what I chose |
|---|---|---|
| TF-IDF cosine similarity | Sentence embeddings (e.g. `sentence-transformers`) | Embeddings generalize better to paraphrased/semantically-equivalent-but-lexically-different tickets, which is a real weakness here. But they add a model dependency, slower cold start, and are harder to explain/debug in a support-tooling context where agents (and Solari) will ask "why did it show me this." For this ticket language (fairly literal, not heavily paraphrased) TF-IDF gets the same top matches at much lower cost. I'd revisit this with more/messier real data. |
| Fixed similarity threshold for "no match" | A learned/calibrated threshold, or a relative-gap heuristic (top1 vs top2 margin) | A fixed threshold is transparent and tunable via a CLI flag, but it's calibrated on 4 examples and will drift as real ticket phrasing varies. A gap-based heuristic (noticed in testing: genuine matches have top1 ≫ top2, the deliberate non-match has top1 ≈ top2) is a stronger signal but adds complexity I didn't think was justified for v1 — noted as a near-term improvement. |
| In-memory, rebuilt-on-run index | Persistent vector index / search service | Matches today's and next year's assumed scale without infra. Revisit if ticket volume or latency requirements exceed a single process, or if the agent-facing tool needs to be a shared service rather than a CLI. |
| CLI first, Streamlit dashboard added after | Web UI as the primary interface from the start | I built and verified the CLI first since it's the fastest way to prove the matching logic end-to-end with no UI framework in the critical path. `dashboard.py` (same `ticket_matcher.py` underneath, same no-match handling) was added afterward purely for live-demo convenience. The real production integration point is still the ticketing system itself, not either interface. |
| Added a second, independent static (vanilla JS) front-end for GitHub Pages | Rewriting the whole app in JS, or skipping a publicly-hostable link entirely | GitHub Pages can't run Python, so hosting the real Streamlit app there isn't possible without a full rewrite. Rather than abandon either the Python app or a public GitHub Pages link, I ported just the matching logic (`docs/matcher.js`) to vanilla JS and verified it reproduces the Python version's scores exactly on the example tickets. The cost: it's now two codebases to keep in sync by hand, and its ticket persistence is `localStorage` (per-browser) rather than a shared file, since a static page has nothing to write a shared file to. |
| Match on problem text only | Match on problem + resolution text combined | Resolution text isn't available for the new ticket (it hasn't happened yet), so including it in the historical side only would bias matches toward tickets with verbose resolutions rather than similar problems. |

## What I'd do differently with more time, data, or budget

- **Evaluate against labeled "true duplicate" pairs.** Right now matching quality is judged by
  eyeballing 4 examples. With more data I'd want a small labeled set of "ticket A and ticket B are
  the same underlying issue" pairs to actually measure precision/recall and tune the threshold
  properly, rather than by inspection.
- **Try embeddings once there's messier, more paraphrased real data.** Synthetic tickets are
  fairly literal; real customer language is not. I'd re-run the embeddings-vs-TF-IDF comparison on
  a real sample before committing either way.
- **Incremental indexing.** Every processed ticket is now persisted (`ticket_store.py`) as an
  open, unresolved entry in `tickets.json`, so the corpus grows with use rather than staying
  frozen at the 40 seed tickets — but the TF-IDF index itself still refits from scratch on each
  load rather than updating in place. At real scale and with a live ticket stream, I'd want true
  incremental indexing instead.
- **Write back the resolution.** A saved ticket has no `resolution_notes` until an agent actually
  resolves it — there's no mechanism yet for closing that loop (agent marks it resolved, notes
  get added, status flips from "open"). That's the natural next step once this is more than a
  demo.
- **Dedup before saving.** Right now every processed ticket is appended as-is, even if it's a
  near-duplicate of something already on file. Worth checking similarity against the top match
  before persisting, so the dataset doesn't fill up with redundant entries.
- **Feedback loop.** Let agents mark "yes, this was actually the same issue" / "no, unrelated" on
  suggested matches, and feed that back into tuning the threshold and, eventually, into a ranking
  model.
- **Real ticketing-system integration** (Zendesk/Intercom/etc.) instead of flat JSON files, plus a
  lightweight API or plugin surface so this slots into the agent's existing workflow instead of
  being a separate CLI they have to remember to run.
- **Category-aware re-ranking.** Historical tickets do have category/tags; once a candidate set is
  found by text similarity, a secondary signal (e.g. boosting same-category matches) could
  sharpen ranking, but I didn't want to add it without evidence it improves results on real data.

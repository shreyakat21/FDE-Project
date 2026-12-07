# Support Ticket Similarity Assistant

Given a new support ticket, finds the most similar past tickets and shows how each was resolved,
so an agent doesn't have to re-solve something Solari has already answered.

See [`SOLUTION_DESIGN.md`](SOLUTION_DESIGN.md) for the problem restatement, assumptions,
architecture, and trade-offs.

## Setup

```powershell
pip install -r requirements.txt
```

Requires Python 3.10+. Only dependencies are `scikit-learn`, `numpy`, and (for the dashboard)
`streamlit`.

## Run it

### Option A: web dashboard

```powershell
streamlit run dashboard.py
```

Opens an interactive page in your browser: pick one of the four example tickets (or type your
own subject/description), click **Find similar tickets**, and see ranked matches with scores,
category/tags, and resolution notes — including the "no strong match" case for the Snowflake
ticket. `--top-n` and the no-match threshold are adjustable sliders in the sidebar. Every ticket
you submit is saved into the historical dataset (see "New tickets get saved" below) and is
immediately searchable in later queries in the same session.

### Option B: CLI

```powershell
python match.py starter_kit/data/new_tickets_example.json
```

This runs all four example new tickets (including the deliberate "no good historical match"
Snowflake case) against the 40-ticket historical dataset and prints the top-3 candidate matches
for each, with similarity score, category/tags, and the resolution notes.

Options:

```powershell
# Show more/fewer candidates
python match.py starter_kit/data/new_tickets_example.json --top-n 5

# Adjust the "no strong match" cutoff (default 0.45, cosine similarity)
python match.py starter_kit/data/new_tickets_example.json --threshold 0.3

# Use a different historical dataset
python match.py starter_kit/data/new_tickets_example.json --historical path/to/other.json

# Bonus: condense each matched resolution into a one-line AI summary
# (requires `pip install anthropic` and an ANTHROPIC_API_KEY env var;
# silently falls back to the raw resolution text if either is missing)
python match.py starter_kit/data/new_tickets_example.json --summarize

# Don't persist the processed tickets into the historical dataset
python match.py starter_kit/data/new_tickets_example.json --no-save
```

Input format for new tickets (one or many) — see `starter_kit/data/new_tickets_example.json`:

```json
{"new_tickets": [{"ticket_id": "NT-1", "subject": "...", "description": "..."}]}
```

## How it works, briefly

- Historical tickets are embedded with TF-IDF over `subject + description`.
- A new ticket is vectorized against that same vocabulary and ranked by cosine similarity.
  Scores are shown as a percentage (cosine similarity × 100).
- Matches below the similarity threshold are flagged as "no strong match" rather than silently
  shown as if they were confident answers.
- `ticket_matcher.py` holds the matching logic, shared by both the CLI and the dashboard;
  `match.py` is the CLI, `dashboard.py` is the Streamlit UI, `summarizer.py` is the optional
  bonus LLM summarizer (CLI-only, not wired into the dashboard), `ticket_store.py` persists
  new tickets into the historical dataset.

## New tickets get saved

Every ticket you process (CLI or dashboard) is appended to `starter_kit/data/tickets.json` as
an **open** ticket — no resolution yet, since it hasn't been resolved. It's immediately part of
the searchable history: the next ticket you process (same session or a later run) can match
against it. This is intentionally simple — it's a flat-file append, not a real database — but it
means the assistant's corpus grows from use instead of staying frozen at the 40 seed tickets.
Use `--no-save` on the CLI to skip this (handy for repeatedly re-running the bundled example file
without accumulating duplicates).

## What's not handled / known limitations

- **No real ticketing-system integration.** This reads flat JSON files. A production version
  would plug into Zendesk/Intercom/whatever Solari uses.
- **The TF-IDF index itself isn't incremental.** New tickets persist to `tickets.json` (see
  above), but the index is refit from scratch on the next load rather than updated in place.
  Fine at today's (and next year's assumed) data volume; would need true incremental indexing at
  much larger scale or with a live ticket stream.
- **New tickets are saved with no resolution and no category/tags**, since they haven't been
  resolved yet. There's no mechanism (yet) for an agent to go back and fill in the resolution
  once the ticket is actually closed — that write-back is a natural next step, not built here.
- **No dedup.** Running the example file repeatedly (without `--no-save`) will keep appending
  near-identical tickets; there's no check for "this is basically the same ticket as one already
  on file."
- **Threshold is calibrated on only 4 example tickets**, not a labeled validation set. It's a
  reasonable starting point, not a tuned production value — see `SOLUTION_DESIGN.md` for how I'd
  validate it properly with more data.
- **No handling for near-duplicate or paraphrased historical tickets** (e.g. two historical
  tickets about the exact same bug, worded differently) — they'd currently just show up as
  separate, possibly redundant, results.
- **English-only, and assumes reasonably clean input text.** No spelling-correction, translation,
  or HTML/signature stripping.
- **`--summarize` is best-effort.** It degrades to plain resolution text if no API key/package is
  present, and on any API error — it's additive, never required for the core flow to work.

## Testing

Manually verified end-to-end against all four tickets in `starter_kit/data/new_tickets_example.json`:
three resolve to a clear single best match (password reset, blank revenue chart, duplicate
charge), and the Snowflake integration ticket correctly falls below the no-match threshold while
still showing its closest (low-confidence) candidates.

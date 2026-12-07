# Support Ticket Similarity Assistant

Given a new support ticket, finds the most similar past tickets and shows how each was resolved,
so an agent doesn't have to re-solve something Solari has already answered.

**Live demo:** _not yet deployed — see [Deploying](#deploying-the-live-demo) below to set this up;
once deployed, replace this line with the `https://<your-app>.streamlit.app` URL._

See [`SOLUTION_DESIGN.md`](SOLUTION_DESIGN.md) for the problem restatement, assumptions,
architecture, and trade-offs this build is judged on.

## What this application actually does

Solari Analytics' support agents handle ~150 new tickets a day. The recurring problem: an agent
gets a ticket, has no visibility into whether Solari has already solved the same (or a very
similar) issue before, and either burns time re-deriving a fix from scratch or — worse — gives a
customer a different answer than another customer already got last month for the same root
cause. This tool closes that gap: paste in a new ticket's subject and description, and it
searches a historical ticket archive for the closest precedents and surfaces exactly how each one
was resolved, so the agent can reuse a known-good answer instead of guessing.

Concretely, end to end:

1. **You give it a new ticket** — just a subject and a description, the same two fields an agent
   actually has when a ticket first lands (no category or tags required, since a brand-new ticket
   usually hasn't been triaged yet).
2. **It searches the historical archive** (`starter_kit/data/tickets.json`, 40 seed tickets
   covering auth, billing, sync, performance, permissions, exports, rendering, and API issues) for
   the tickets whose *problem description* is textually closest to the new one, using TF-IDF +
   cosine similarity (see "Tech stack" below for why this and not keyword matching or embeddings).
3. **It ranks and returns the top matches** with a similarity score (shown as a percentage),
   the matched ticket's category/tags, and — critically — its `resolution_notes`: the actual
   explanation of root cause and fix an agent wrote up last time. That's the payoff: the agent
   doesn't just learn "this looks similar," they get the answer that already worked.
4. **If nothing historical is a good match** (calibrated threshold, default 45% similarity), it
   says so explicitly instead of confidently pointing the agent at the wrong precedent — shown
   directly by the deliberately-unmatched "Snowflake integration" example ticket included in the
   starter kit.
5. **It saves the new ticket back into the archive** as an "open" (unresolved) entry, so the
   assistant's corpus grows every time it's used instead of staying frozen at the 40 seed tickets
   — the next similar ticket that comes in can match against it too.

There are two ways to use it: a **Streamlit web dashboard** (type or pick a ticket, click a
button, see results visually — the one meant for a live demo) and a **command-line tool** (batch-
process a JSON file of tickets, useful for scripting or for the optional AI bonus feature). Both
share the exact same matching code underneath, so there's one source of truth for the logic.

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.10+ | Matches the starter kit's provided utility module; fastest stack for this scope. |
| Matching / ML | [scikit-learn](https://scikit-learn.org/) (`TfidfVectorizer`, `cosine_similarity`), [NumPy](https://numpy.org/) | TF-IDF down-weights words common across the whole ticket corpus (e.g. "customer", "dashboard") and up-weights words that actually distinguish one ticket from another — a real, verified improvement over the starter kit's unweighted keyword-overlap scorer. Chosen over sentence embeddings because this dataset's ticket language is fairly literal (not heavily paraphrased), so TF-IDF gets equivalent match quality with no model-download/runtime cost and far easier explainability. See `SOLUTION_DESIGN.md` for the full trade-off discussion. |
| Web dashboard | [Streamlit](https://streamlit.io/) | Pure Python, so the UI layer adds zero new language/toolchain and reuses `ticket_matcher.py` directly — no separate frontend build step, no API layer needed for a tool this scoped. |
| CLI | Python's built-in `argparse` | No dependency needed for a straightforward flag-based CLI. |
| Data store | Flat JSON files (`starter_kit/data/tickets.json`) | The brief's seed data is JSON and the dataset is small (tens of tickets); a real database would be premature infrastructure at this scale (see `SOLUTION_DESIGN.md`'s architecture trade-offs). New tickets are appended here (`ticket_store.py`) so the archive grows with use. |
| Optional AI bonus | [Anthropic Claude API](https://docs.anthropic.com/) via the `anthropic` Python SDK | One-line LLM summary of a matched ticket's resolution, CLI-only, behind a flag, fails open to plain text with no key configured — additive, never required for the core deliverable. |
| Hosting (live demo) | [Streamlit Community Cloud](https://streamlit.io/cloud) | Free hosting built specifically for Streamlit apps — deploys this exact codebase with no rewrite. **Not GitHub Pages**: GitHub Pages only serves static files (HTML/CSS/JS) and cannot execute a Python process, so it can't run this app as built; hosting here would require reimplementing the matching logic in client-side JavaScript, which wasn't worth the trade-off for this scope. |
| Version control | Git / GitHub | Standard; repo is public so Streamlit Cloud can deploy from it on the free tier. |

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

### Deploying the live demo

This runs on [Streamlit Community Cloud](https://streamlit.io/cloud), not GitHub Pages (see
"Tech stack" above for why). To deploy your own copy from this repo:

1. Make sure the repo is pushed to GitHub and public (or grant Streamlit access if private) —
   it already is: [github.com/shreyakat21/FDE-Project](https://github.com/shreyakat21/FDE-Project).
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with your GitHub account.
3. Click **New app**, choose this repository, branch `main`, and set the main file path to
   `support-ticket-similarity/dashboard.py` (or `dashboard.py` if you deployed from inside this
   folder as its own repo root).
4. Click **Deploy**. Streamlit Cloud installs `requirements.txt` automatically and gives you a
   URL like `https://<app-name>.streamlit.app` within a minute or two.
5. Replace the "Live demo" placeholder at the top of this README with that URL.

**Known limitation of the hosted version:** the container's filesystem resets whenever the app
restarts (inactivity timeout, redeploy, etc.), so tickets saved via "New tickets get saved"
(below) won't persist across a cold restart the way they do when you run this locally — that's a
property of free static-container hosting, not a bug in `ticket_store.py`.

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

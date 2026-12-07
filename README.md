# Support Ticket Similarity Assistant

Given a new support ticket, finds the most similar past tickets and shows how each was resolved.

**Live demo:** [shreyakat21.github.io/FDE-Project](https://shreyakat21.github.io/FDE-Project/)
— no install needed, runs in your browser.

## Docs

| File | Contents |
|---|---|
| `SOLUTION_DESIGN.md` | Problem, assumptions, trade-offs *(the required case-study deliverable)* |
| `REQUIREMENTS.md` | What was actually required, as explicit requirements |
| `ARCHITECTURE.md` | Diagrams, components, data flow |

## What it does

1. You give it a ticket's subject + description.
2. It finds the most similar past tickets and shows how each was **resolved**.
3. If nothing matches well, it says so instead of guessing.
4. It saves the new ticket so future tickets can match against it too.

**How:** TF-IDF + cosine similarity over ticket text (see `SOLUTION_DESIGN.md` for why not
embeddings or plain keyword matching).

## Tech stack

- **Python** — matching logic (`scikit-learn` TF-IDF + cosine similarity), CLI, Streamlit dashboard
- **Vanilla JS/HTML/CSS** — a dependency-free port for the GitHub Pages demo (no backend available there)
- **Flat JSON files** — the "database"; new tickets get appended
- **Anthropic API** *(optional)* — one-line AI summary of a resolution, CLI-only, opt-in

## Run it

### 1. Web demo (no install)

Already live → [shreyakat21.github.io/FDE-Project](https://shreyakat21.github.io/FDE-Project/)

To run it locally instead:
```powershell
python -m http.server 8503 --directory docs
```
Open `http://localhost:8503`.

### 2. Python dashboard

```powershell
pip install -r requirements.txt
streamlit run dashboard.py
```

### 3. CLI

```powershell
pip install -r requirements.txt
python match.py starter_kit/data/new_tickets_example.json
```

Useful flags: `--top-n 5`, `--threshold 0.3`, `--no-save` (don't persist), `--summarize`
(AI one-line resolution summary, needs `ANTHROPIC_API_KEY`).

## Known limitations

- No real ticketing-system integration — reads flat JSON files only
- New tickets save with no resolution/category yet (nothing writes that back later)
- No dedup — re-running the same ticket adds it again
- Threshold tuned by eye on 4 example tickets, not a labeled dataset
- English only, assumes clean input text
- The GitHub Pages JS version is a hand-written port of the Python matcher, kept in sync
  manually — not shared code
- GitHub Pages saves new tickets to your browser's local storage only (not shared/shared file)

## Testing

Verified by hand against all 4 example tickets (3 strong matches + the deliberate Snowflake
no-match case) — both the Python CLI and the GitHub Pages JS version produce identical scores.

"""
Streamlit dashboard for the Support Ticket Similarity Assistant.

Same matching logic as match.py (ticket_matcher.py) -- this is just a
visual front-end for demoing the "agent gets a new ticket, sees similar
past tickets" flow. The AI summarizer bonus is intentionally left out of
the dashboard; the case study treats it as optional, and the required
flow is text-similarity matching, not an LLM call.

Run with: streamlit run dashboard.py
"""
import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))
from ticket_matcher import TicketMatcher
from ticket_store import append_new_ticket

st.set_page_config(page_title="Ticket Similarity Assistant", page_icon="🎫", layout="wide")

BASE_DIR = Path(__file__).resolve().parent
HISTORICAL_PATH = BASE_DIR / "starter_kit" / "data" / "tickets.json"
EXAMPLES_PATH = BASE_DIR / "starter_kit" / "data" / "new_tickets_example.json"


@st.cache_resource
def get_matcher() -> TicketMatcher:
    return TicketMatcher.from_file(HISTORICAL_PATH)


@st.cache_data
def get_examples() -> list[dict]:
    with open(EXAMPLES_PATH, encoding="utf-8") as f:
        return json.load(f)["new_tickets"]


matcher = get_matcher()
examples = get_examples()

st.title("🎫 Support Ticket Similarity Assistant")
st.caption(
    f"Searches {len(matcher.historical_tickets)} historical tickets for the closest matches "
    "to a new one, using TF-IDF + cosine similarity over subject + description."
)

with st.sidebar:
    st.header("Settings")
    top_n = st.slider("Candidates to show", min_value=1, max_value=10, value=3)
    threshold = st.slider(
        "No-match threshold", min_value=0.0, max_value=1.0, value=0.45, step=0.01,
        help="Below this cosine-similarity score, the top match is flagged as low-confidence.",
    )
    st.divider()
    st.subheader("Load an example")
    example_labels = ["(none)"] + [f"{e['ticket_id']}: {e['subject']}" for e in examples]
    chosen = st.selectbox("Example new tickets", example_labels)

default_subject, default_description = "", ""
if chosen != "(none)":
    ex = examples[example_labels.index(chosen) - 1]
    default_subject, default_description = ex["subject"], ex["description"]

col1, col2 = st.columns([1, 1])
with col1:
    subject = st.text_input("New ticket subject", value=default_subject)
    description = st.text_area("New ticket description", value=default_description, height=150)
    search = st.button("Find similar tickets", type="primary")

with col2:
    st.subheader("Results")

    if search:
        if not subject and not description:
            st.warning("Enter a subject or description first.")
        else:
            new_ticket = {"subject": subject, "description": description}
            matches = matcher.find_similar(new_ticket, top_n=top_n, no_match_threshold=threshold)
            strong = matcher.has_strong_match(matches, threshold)

            if not strong:
                st.error(
                    "No strong historical match found (best score below threshold). "
                    "Showing closest candidates for reference only."
                )
            else:
                st.success("Similar past tickets found:")

            for rank, m in enumerate(matches, start=1):
                t = m.ticket
                with st.container(border=True):
                    header_col, score_col = st.columns([4, 1])
                    with header_col:
                        st.markdown(f"**#{rank}  {t['ticket_id']} — {t['subject']}**")
                        tags = ", ".join(t.get("tags", []))
                        st.caption(f"category: {t.get('category', '—')}  |  tags: {tags}")
                    with score_col:
                        st.metric("score", f"{m.score * 100:.0f}%")
                    st.write(t.get("resolution_notes", "(no resolution on file)"))

            stored = append_new_ticket(new_ticket, HISTORICAL_PATH)
            get_matcher.clear()  # so the next search includes this ticket in the corpus
            st.caption(
                f"Saved as **{stored['ticket_id']}** in the historical dataset (status: open) "
                "— it'll show up as a candidate match for future tickets."
            )
    else:
        st.info("Enter a ticket (or pick an example from the sidebar) and click **Find similar tickets**.")

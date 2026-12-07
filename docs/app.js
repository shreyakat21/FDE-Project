/* UI wiring for the static dashboard. Depends on matcher.js and ticketStore.js. */

let seedTickets = [];
let examples = [];
let matcher = null;

const topNInput = document.getElementById("topN");
const topNValue = document.getElementById("topNValue");
const thresholdInput = document.getElementById("threshold");
const thresholdValue = document.getElementById("thresholdValue");
const exampleSelect = document.getElementById("exampleSelect");
const resetBtn = document.getElementById("resetBtn");
const corpusCount = document.getElementById("corpusCount");
const subjectInput = document.getElementById("subjectInput");
const descriptionInput = document.getElementById("descriptionInput");
const findBtn = document.getElementById("findBtn");
const resultsArea = document.getElementById("resultsArea");

function allTickets() {
  return [...seedTickets, ...loadUserTickets()];
}

function rebuildMatcher() {
  matcher = new TicketMatcher(allTickets());
  corpusCount.textContent = `Searching ${matcher.historicalTickets.length} historical tickets.`;
}

function renderResults(newTicket) {
  const topN = parseInt(topNInput.value, 10);
  const threshold = parseInt(thresholdInput.value, 10) / 100;

  const matches = matcher.findSimilar(newTicket, topN);
  const strong = matcher.hasStrongMatch(matches, threshold);

  const parts = [];
  if (!strong) {
    parts.push(
      `<div class="banner error">No strong historical match found (best score below threshold). Showing closest candidates for reference only.</div>`
    );
  } else {
    parts.push(`<div class="banner success">Similar past tickets found:</div>`);
  }

  matches.forEach((m, i) => {
    const t = m.ticket;
    const tags = (t.tags || []).join(", ");
    const pct = Math.round(m.score * 100);
    parts.push(`
      <div class="match-card">
        <div class="match-header">
          <div>
            <p class="match-title">#${i + 1}  ${escapeHtml(t.ticket_id)} — ${escapeHtml(t.subject)}</p>
            <p class="match-meta">category: ${escapeHtml(t.category || "—")} | tags: ${escapeHtml(tags)}</p>
          </div>
          <div class="match-score">${pct}%</div>
        </div>
        <p class="match-resolution">${escapeHtml(t.resolution_notes || "(no resolution on file)")}</p>
      </div>
    `);
  });

  const stored = appendNewTicket(newTicket, allTickets());
  rebuildMatcher();
  parts.push(
    `<p class="saved-note">Saved as <strong>${stored.ticket_id}</strong> in your browser's local ticket store (status: open) — it'll show up as a candidate match for future tickets in this browser.</p>`
  );

  resultsArea.innerHTML = parts.join("");
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

function populateExamples() {
  examples.forEach((ex, i) => {
    const opt = document.createElement("option");
    opt.value = String(i);
    opt.textContent = `${ex.ticket_id}: ${ex.subject}`;
    exampleSelect.appendChild(opt);
  });
}

exampleSelect.addEventListener("change", () => {
  const idx = parseInt(exampleSelect.value, 10);
  if (idx === -1) return;
  const ex = examples[idx];
  subjectInput.value = ex.subject;
  descriptionInput.value = ex.description;
});

topNInput.addEventListener("input", () => {
  topNValue.textContent = topNInput.value;
});

thresholdInput.addEventListener("input", () => {
  thresholdValue.textContent = `${thresholdInput.value}%`;
});

findBtn.addEventListener("click", () => {
  const subject = subjectInput.value.trim();
  const description = descriptionInput.value.trim();
  if (!subject && !description) {
    resultsArea.innerHTML = `<div class="banner error">Enter a subject or description first.</div>`;
    return;
  }
  renderResults({ subject, description });
});

resetBtn.addEventListener("click", () => {
  clearUserTickets();
  rebuildMatcher();
  resultsArea.innerHTML = `<p class="hint">Cleared. Enter a ticket (or pick an example from the sidebar) and click <strong>Find similar tickets</strong>.</p>`;
});

async function init() {
  const [ticketsRes, examplesRes] = await Promise.all([
    fetch("data/tickets.json"),
    fetch("data/new_tickets_example.json"),
  ]);
  const ticketsData = await ticketsRes.json();
  const examplesData = await examplesRes.json();

  seedTickets = ticketsData.tickets;
  examples = examplesData.new_tickets;

  populateExamples();
  rebuildMatcher();
}

init();

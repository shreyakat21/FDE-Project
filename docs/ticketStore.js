/*
 * Client-side port of ticket_store.py. The Python version appends new
 * tickets to a shared tickets.json file on disk; a static page served
 * from GitHub Pages has no backend to write to, so this version keeps
 * user-submitted tickets in the browser's localStorage instead -- they
 * persist across reloads in that browser, but aren't shared with anyone
 * else viewing the page. That trade-off is documented in the README.
 */

const LOCAL_STORAGE_KEY = "ticket-similarity-assistant:user-tickets";

function loadUserTickets() {
  try {
    return JSON.parse(localStorage.getItem(LOCAL_STORAGE_KEY) || "[]");
  } catch {
    return [];
  }
}

function saveUserTickets(tickets) {
  localStorage.setItem(LOCAL_STORAGE_KEY, JSON.stringify(tickets));
}

function nextTicketId(allTickets) {
  let max = 1000;
  for (const t of allTickets) {
    const m = /^T-(\d+)$/.exec(t.ticket_id || "");
    if (m) max = Math.max(max, parseInt(m[1], 10));
  }
  return `T-${max + 1}`;
}

function appendNewTicket(newTicket, allTicketsSoFar) {
  const record = {
    ticket_id: nextTicketId(allTicketsSoFar),
    category: newTicket.category || "uncategorized",
    subject: newTicket.subject || "",
    description: newTicket.description || "",
    resolution_notes: newTicket.resolution_notes || "",
    tags: newTicket.tags || [],
    created_at: new Date().toISOString().slice(0, 10),
    status: "open",
  };
  const userTickets = loadUserTickets();
  userTickets.push(record);
  saveUserTickets(userTickets);
  return record;
}

function clearUserTickets() {
  localStorage.removeItem(LOCAL_STORAGE_KEY);
}

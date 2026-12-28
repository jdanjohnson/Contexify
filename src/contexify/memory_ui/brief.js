"use strict";

const board = document.querySelector("#cards");
const labels = {guess: "Guess", supported: "Supported", confirmed: "Confirmed", conflicted: "Conflicted"};

function add(parent, tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  parent.append(node);
  return node;
}

function show(cards, offset) {
  board.replaceChildren();
  const card = cards[offset];
  if (!card) {
    add(board, "p", offset ? "No more open follow-ups." : "No open follow-ups.", "stack empty");
    return;
  }
  const panel = add(board, "article", "", "stack brief-card");
  const header = add(panel, "header", "", "brief-person");
  add(header, "p", `Contact ${offset + 1} of ${cards.length}`, "eyebrow");
  add(header, "h2", card.person);
  const details = add(header, "div", "", "metadata");
  if (card.strength !== null) add(details, "span", `Relationship strength: ${card.strength}/100`);
  if (card.last_touch) add(details, "span", "Last contact: " + card.last_touch);
  if (card.relationship_type) add(details, "span", "Relationship: " + card.relationship_type);
  if (card.cadence_days) {
    const row = add(panel, "div", "", "brief-item");
    add(row, "p", "Follow-up due", "claim-value");
    add(row, "span", `Owner cadence: every ${card.cadence_days} ${card.cadence_days === 1 ? "day" : "days"}`,
      "metadata");
  }
  for (const item of card.items) {
    const row = add(panel, "div", "", "brief-item");
    add(row, "div", item.field, "claim-field");
    add(row, "p", item.value, "claim-value");
    const meta = add(row, "div", "", "metadata");
    add(meta, "span", labels[item.state], "badge " + item.state);
    add(meta, "span", item.kind);
    add(meta, "small", "Sources: " + item.sources.join(", "));
  }
  const footer = add(panel, "footer", "", "brief-footer");
  const next = add(footer, "button", "Next", "primary");
  next.type = "button";
  next.addEventListener("click", () => {
    show(cards, offset + 1);
    const nextTarget = board.querySelector("h2, .empty");
    nextTarget.tabIndex = -1;
    nextTarget.focus();
  });
  add(footer, "span", "Leaves this follow-up open.", "header-meta");
}

fetch("/api/data").then(response => {
  if (!response.ok) throw new Error("Workspace unavailable");
  return response.json();
}).then(({as_of, cards}) => {
  document.querySelector("#as-of").textContent = "Workspace as of " + as_of;
  show(cards, 0);
}).catch(() => {
  board.textContent = "Could not load this workspace.";
});

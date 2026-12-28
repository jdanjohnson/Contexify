"use strict";

const search = document.querySelector("#search");
const filters = document.querySelector("#filters");
const facts = document.querySelector("#facts");
const notice = document.querySelector("#notice");
const identity = document.querySelector("#identity");
const relationshipForm = document.querySelector("#relationship-form");
const states = {all: "All facts", guess: "Guess", supported: "Supported",
  confirmed: "Confirmed", conflicted: "Conflicted"};
let snapshot;
let filter = "all";
let saving = false;

function element(parent, tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  parent.append(node);
  return node;
}

function button(parent, label, onClick, className) {
  const node = element(parent, "button", label, className);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}

function message(text, status = "") {
  notice.textContent = text;
  notice.dataset.status = status;
}

async function read(response) {
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not load this workspace");
  return data;
}

async function edit(action, data, confirmation) {
  if (saving) return false;
  saving = true;
  try {
    const updated = await read(await fetch("/api/edit", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({revision: snapshot.revision, action, ...data})
    }));
    const contact = relationshipForm.elements.person;
    const previousPerson = contact.value;
    const previousOverrides = snapshot.overrides[previousPerson];
    snapshot = updated;
    render();
    if ((action === "override" && contact.value === data.person) ||
        contact.value !== previousPerson ||
        JSON.stringify(snapshot.overrides[contact.value]) !== JSON.stringify(previousOverrides)) {
      renderRelationship();
    }
    message(confirmation, "saved");
    return true;
  } catch (error) {
    message(error.message, "error");
    return false;
  } finally {
    saving = false;
  }
}

function factCard(stack, fact) {
  const article = element(stack, "article");
  element(article, "div", fact.field, "claim-field");
  element(article, "p", fact.value, "claim-value");
  const metadata = element(article, "div", "", "metadata");
  element(metadata, "span", states[fact.state], "badge " + fact.state);
  element(metadata, "span", fact.last_seen);
  for (const source of fact.sources) {
    if (Object.hasOwn(fact.source_links, source)) {
      const link = element(metadata, "a", source);
      link.href = fact.source_links[source];
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    } else {
      element(metadata, "span", source);
    }
  }
  if (!snapshot.can_edit || fact.field === "different people") return;
  const actions = element(article, "div", "", "actions");
  const panel = element(article, "div");
  if (fact.state !== "confirmed") {
    button(actions, "Confirm", () => edit("confirm", {id: fact.id}, "Fact confirmed."), "confirm");
  }
  button(actions, "Correct", () => {
    panel.replaceChildren();
    const form = element(panel, "form", "", "edit");
    const value = element(form, "textarea");
    value.setAttribute("aria-label", "Correct " + fact.field);
    value.value = fact.value;
    value.maxLength = 4000;
    value.required = true;
    const formActions = element(form, "div", "", "actions");
    element(formActions, "button", "Save correction").type = "submit";
    button(formActions, "Cancel", () => panel.replaceChildren());
    form.addEventListener("submit", event => {
      event.preventDefault();
      edit("correct", {id: fact.id, value: value.value}, "Correction saved.");
    });
    value.focus();
  });
  button(actions, "Forget", () => {
    panel.replaceChildren();
    panel.className = "forget-check";
    element(panel, "p", "Forget this field and its previous values? Original records are not deleted.");
    const formActions = element(panel, "div", "", "actions");
    button(formActions, "Forget field", () => edit("forget", {id: fact.id}, "Field forgotten."), "forget");
    button(formActions, "Cancel", () => panel.replaceChildren());
  }, "forget");
}

function renderRelationship() {
  const fields = relationshipForm.elements;
  const owner = snapshot.overrides[fields.person.value] || {};
  fields.ptype.defaultValue = fields.ptype.value =
    owner.ptype === undefined ? owner.relationship_type || "" : owner.ptype || "";
  fields.cadence_days.defaultValue = fields.cadence_days.value = owner.cadence_days ?? "";
  fields.contacted_at.defaultValue = fields.contacted_at.value = (owner.contacted_at || "").slice(0, 10);
  fields.tags.defaultValue = fields.tags.value = (owner.tags || []).join(", ");
  fields.hidden.defaultChecked = fields.hidden.checked = Boolean(owner.hidden);
}

function render() {
  document.querySelector("#count").textContent = `${snapshot.facts.length} facts on file`;
  document.querySelector("#as-of").textContent = "Workspace as of " + snapshot.as_of;
  identity.hidden = !snapshot.can_edit;
  const people = document.querySelector("#people");
  people.replaceChildren();
  for (const name of snapshot.people) element(people, "option").value = name;
  relationshipForm.parentElement.hidden = !snapshot.can_edit || !snapshot.people.length;
  const contacts = relationshipForm.elements.person;
  const selected = contacts.value;
  if (Array.from(contacts.options, option => option.value).join("\n") !== snapshot.people.join("\n")) {
    contacts.replaceChildren();
    for (const name of snapshot.people) element(contacts, "option", name).value = name;
  }
  if (snapshot.people.includes(selected)) contacts.value = selected;
  for (const choice of filters.querySelectorAll("button")) {
    choice.setAttribute("aria-pressed", choice.dataset.filter === filter);
  }
  const query = search.value.trim().toLowerCase();
  const groups = new Map();
  for (const fact of snapshot.facts) {
    if (filter !== "all" && fact.state !== filter) continue;
    if (!`${fact.subject} ${fact.field} ${fact.value} ${fact.sources.join(" ")}`.toLowerCase().includes(query)) continue;
    if (!groups.has(fact.subject)) groups.set(fact.subject, []);
    groups.get(fact.subject).push(fact);
  }
  facts.replaceChildren();
  for (const [subject, rows] of groups) {
    const section = element(facts, "section");
    element(section, "h2", subject === "owner" ? "Owner profile" : subject);
    const stack = element(section, "div", "", "stack");
    for (const fact of rows) factCard(stack, fact);
  }
  if (!groups.size) element(facts, "p", "No matching facts.");
}

for (const [state, label] of Object.entries(states)) {
  button(filters, label, () => { filter = state; if (snapshot) render(); }).dataset.filter = state;
}
search.addEventListener("input", () => { if (snapshot) render(); });
document.querySelector("#identity-form").addEventListener("submit", async event => {
  event.preventDefault();
  const fields = new FormData(event.currentTarget);
  const form = event.currentTarget;
  const action = event.submitter.value;
  const updated = await edit(action, {person: fields.get("person"), other: fields.get("other")},
    action === "merge" ? "People merged." : "People kept separate.");
  if (updated) form.reset();
});
relationshipForm.elements.person.addEventListener("change", renderRelationship);
relationshipForm.parentElement.addEventListener("toggle", () => {
  if (relationshipForm.parentElement.open) renderRelationship();
});
relationshipForm.addEventListener("submit", async event => {
  event.preventDefault();
  const fields = relationshipForm.elements;
  const changes = {};
  if (fields.ptype.value.trim() !== fields.ptype.defaultValue) changes.ptype = fields.ptype.value.trim() || null;
  if (fields.cadence_days.value !== fields.cadence_days.defaultValue) {
    changes.cadence_days = fields.cadence_days.value ? Number(fields.cadence_days.value) : null;
  }
  if (fields.contacted_at.value !== fields.contacted_at.defaultValue) {
    changes.contacted_at = fields.contacted_at.value || null;
  }
  const tags = value => value.split(",").map(tag => tag.trim()).filter(Boolean);
  const currentTags = tags(fields.tags.value);
  if (JSON.stringify(currentTags) !== JSON.stringify(tags(fields.tags.defaultValue))) changes.tags = currentTags;
  if (fields.hidden.checked !== fields.hidden.defaultChecked) changes.hidden = fields.hidden.checked;
  if (!Object.keys(changes).length) {
    message("No relationship changes.");
    return;
  }
  await edit("override", {person: fields.person.value, fields: changes}, "Relationship saved.");
});
fetch("/api/data").then(read).then(data => {
  snapshot = data;
  render();
  if (!data.can_edit) message("Read-only: restart Memory with --input to edit the original proposal file.");
}).catch(() => message("Could not load workspace facts.", "error"));

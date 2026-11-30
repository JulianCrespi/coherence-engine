"use strict";

const element = id => document.getElementById(id);
const followButton = element("follow");
const dayNavigation = element("days");
const dateFormat = new Intl.DateTimeFormat("en", {
  weekday: "long", month: "short", day: "numeric", timeZone: "UTC",
});
const shortDateFormat = new Intl.DateTimeFormat("en", {
  month: "short", day: "numeric", timeZone: "UTC",
});
const recordFamily = {
  confluence: "Confluence", jira: "Jira", salesforce: "Salesforce", zendesk: "Zendesk",
  git: "Git", zoom: "Zoom", emails: "Email", datadog: "Datadog",
};
let data = null;
let selected = null;
let followsLatest = true;
let navSignature = "";

function node(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text) item.textContent = text;
  return item;
}

function renderDays() {
  const signature = JSON.stringify([selected, data.days.map(day => [day.available, day.verified])]);
  if (signature === navSignature) return;
  navSignature = signature;
  const focusedDay = document.activeElement?.dataset.day;
  const weeks = [];
  for (let offset = 0; offset < data.days.length; offset += 5) {
    const week = node("section", "week");
    week.append(node("h3", "", `Week ${offset / 5 + 1}`));
    const list = node("div", "week-days");
    for (const day of data.days.slice(offset, offset + 5)) {
      const label = day.verified ? "checkpoint verified" : day.available ? "in progress" : "upcoming";
      const button = node("button", "day-button", day.number);
      button.type = "button";
      button.dataset.day = day.number;
      button.dataset.verified = day.verified;
      button.disabled = !day.available && day.number !== selected;
      button.setAttribute("aria-label", `Day ${day.number}, ${label}`);
      if (day.number === selected) button.setAttribute("aria-current", "true");
      list.append(button);
    }
    week.append(list);
    weeks.push(week);
  }
  dayNavigation.replaceChildren(...weeks);
  if (focusedDay) {
    [...dayNavigation.querySelectorAll("button")].find(button => button.dataset.day === focusedDay)?.focus();
  }
}

function renderEvent(event, date) {
  const item = node("li");
  const heading = node("div", "event-heading");
  heading.append(node("strong", "", event.label));
  const stamp = event.timestamp?.match(/^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/);
  if (stamp) {
    const label = stamp[1] === date ? stamp[2] :
      `${shortDateFormat.format(new Date(`${stamp[1]}T12:00:00Z`))} · ${stamp[2]}`;
    heading.append(node("span", "event-time", label));
  }
  item.append(heading);
  const sentences = event.summary.split(/(?<=[.!?])\s+(?=[A-Z])/);
  const preview = event.summary.length > 320 && sentences.length > 2
    ? sentences.slice(0, 2).join(" ") : event.summary;
  item.append(node("p", "story-text", preview));
  if (preview !== event.summary) {
    const detail = node("details", "event-detail");
    detail.append(node("summary", "", "Read the rest"), node("p", "story-text", sentences.slice(2).join(" ")));
    item.append(detail);
  }
  const links = node("div", "record-links");
  for (const record of event.records) {
    if (!record.href.startsWith("/record?path=")) continue;
    const path = new URL(record.href, window.location.href).searchParams.get("path")?.split("/") || [];
    const label = path[0] === "slack" && path[2] ? `Slack · #${path[2]}` :
      recordFamily[path[0]] ? `${recordFamily[path[0]]} · ${record.label}` : record.label;
    const anchor = node("a", "", label);
    anchor.href = record.href;
    anchor.target = "_blank";
    anchor.rel = "noopener";
    links.append(anchor);
  }
  if (links.childElementCount) item.append(links);
  return item;
}

function render() {
  if (!data || !data.days.length) return;
  if (followsLatest || selected === null) {
    selected = data.days.findLast(day => day.available)?.number ?? 1;
  }
  followButton.setAttribute("aria-pressed", String(followsLatest));
  const status = element("run-state");
  const statusText = data.status === "Complete" ? "Simulation complete" :
    data.status === "Stopped" ? "Run stopped" : "Simulation running";
  if (status.textContent !== statusText) status.textContent = statusText;
  status.dataset.state = data.status.toLowerCase();
  element("checkpoint-count").textContent = `${data.verified} of ${data.days.length} checkpoints verified`;
  element("run-progress").value = data.verified;
  element("run-progress").max = data.days.length;
  renderDays();

  const day = data.days.find(row => row.number === selected);
  const date = dateFormat.format(new Date(`${day.date}T12:00:00Z`));
  element("chapter-date").textContent = date;
  element("chapter-title").textContent = `Day ${day.number}`;
  element("chapter-theme").textContent = day.theme || "";
  const parts = [];
  if (day.verified) parts.push("Checkpoint verified");
  else if (day.available && data.status === "Running") parts.push("In progress");
  if (day.artifacts !== null) parts.push(`${day.artifacts} records created`);
  element("chapter-meta").textContent = parts.join(" · ");
  const events = element("events");
  const eventSignature = JSON.stringify([day.date, day.events]);
  if (events.dataset.signature !== eventSignature) {
    events.replaceChildren(...day.events.map(event => renderEvent(event, day.date)));
    events.dataset.signature = eventSignature;
  }
  element("empty").hidden = Boolean(day.events.length);
  element("empty").textContent = day.available ? "No highlights have been recorded for this day." :
    data.status === "Running" ? "Highlights will appear when this day begins." : "This day has no saved events.";
}

async function refresh() {
  const connection = element("connection");
  try {
    const response = await fetch("/story", { cache: "no-store" });
    if (!response.ok) throw new Error("Story unavailable");
    data = await response.json();
    render();
    connection.hidden = true;
  } catch {
    connection.textContent = data ? "Live refresh paused. Showing the last received story." :
      "The simulator has not returned its timeline yet. Retrying automatically.";
    connection.hidden = false;
  }
}

dayNavigation.addEventListener("click", event => {
  const button = event.target.closest("button[data-day]");
  if (!button) return;
  selected = Number(button.dataset.day);
  followsLatest = false;
  render();
});
followButton.addEventListener("click", () => {
  followsLatest = true;
  render();
});
refresh();
window.setInterval(refresh, 20000);

"use strict";

(() => {
  const section = document.getElementById("company-arrival");
  const tabs = [...section.querySelectorAll('[role="tab"]')];
  const employee = document.getElementById("employee-select");
  const appChoices = document.getElementById("app-choices");
  const employeeRecord = document.getElementById("employee-record");
  const appRecord = document.getElementById("app-record");
  const photo = document.getElementById("arrival-photo");
  const photoTitle = document.getElementById("arrival-photo-title");
  const photoCaption = document.getElementById("arrival-photo-caption");
  const photoSource = document.getElementById("arrival-photo-source");
  const photoButtons = [...section.querySelectorAll("[data-photo]")];
  const photoScenes = {
    depot: {
      title: "Inside the cold-storage depot",
      caption: "Aster Harbor’s sensors record the temperature around stored goods.",
      alt: "Temperature sensor mounted beside a refrigerated depot aisle.",
    },
    signal: {
      title: "The network link drops",
      caption: "The sensor keeps logging temperatures while it waits for the connection to return.",
      alt: "A lit sensor and a network gateway with dark indicator windows beside the depot aisle.",
      source: ["Read Bram’s field account", "#daybook/4"],
    },
    delay: {
      title: photoTitle.textContent, caption: photoCaption.textContent, alt: photo.alt,
      source: ["See the two-clock example in Jira", "#daybook/8"],
    },
    jules: {
      title: "Meet Jules",
      caption: "Aster Harbor’s backend reliability engineer traces how the queue replays buffered sensor readings.",
      alt: "Jules leans toward a screen of sensor traces with his headset on.",
      source: ["Read Jules’ first case note", "#story/1"],
    },
  };
  let data;
  let request;

  function text(tag, value, cls = "") {
    const el = document.createElement(tag);
    el.textContent = value;
    if (cls) el.className = cls;
    return el;
  }

  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS(svg.namespaceURI, "use");
    use.setAttribute("href", "/story-icons.svg#" + name);
    svg.append(use);
    return svg;
  }

  function named(iconName, value, cls) {
    const line = text("div", "", cls);
    line.append(icon(iconName), text("span", value));
    return line;
  }

  function sourceDetails(label, value) {
    const details = document.createElement("details");
    details.className = "arrival-source";
    details.append(text("summary", label), text("code", value));
    return details;
  }

  for (const button of photoButtons) {
    button.addEventListener("click", () => {
      const scene = photoScenes[button.dataset.photo];
      for (const item of photoButtons) item.setAttribute("aria-pressed", String(item === button));
      photo.src = button.querySelector("img").src;
      photo.alt = scene.alt;
      document.getElementById("delay-readout").hidden = button.dataset.photo !== "delay";
      document.getElementById("outage-readout").hidden = button.dataset.photo !== "signal";
      photoTitle.textContent = scene.title;
      photoCaption.textContent = scene.caption;
      photoSource.hidden = !scene.source;
      if (scene.source) {
        [photoSource.textContent, photoSource.href] = scene.source;
      } else {
        photoSource.removeAttribute("href");
        photoSource.textContent = "";
      }
    });
  }

  const employeePortraits = {Jules: "jules", Imani: "imani", Inez: "inez"};

  function showEmployee() {
    const record = data.people.find(person => person.name === employee.value);
    const office = named("person", record.name, "record-name");
    const portrait = employeePortraits[record.name];
    if (portrait) {
      const img = document.createElement("img");
      img.src = "/scenes/" + portrait + ".webp";
      img.alt = "Illustrated portrait of " + record.name;
      img.className = "employee-portrait";
      img.width = 64;
      img.height = 64;
      img.addEventListener("error", () => img.remove(), {once: true});
      office.replaceChild(img, office.firstElementChild);
    }
    const terms = text("p", record.level + " · " + record.team, "app-source");
    employeeRecord.replaceChildren(office, text("h4", record.role), terms,
      text("p", record.work, "profile-work"),
      named("agent", "Assigned agent · " + record.agent, "agent-label"),
      text("small", record.period + " of the simulation.", "record-availability"),
      sourceDetails("Roster assignment", record.assignment));
  }

  function showApp(record) {
    for (const button of appChoices.children) button.setAttribute("aria-pressed", String(button.dataset.app === record.app));
    appRecord.replaceChildren(named(record.icon, record.app + " / " + record.source, "app-source"),
      text("h4", record.title), text("blockquote", "“" + record.excerpt + "”"),
      text("small", record.attribution + " · " + record.date, "record-availability"),
      sourceDetails("Source record", "corpus/" + record.sourcePath + "\n" + record.sourceId));
  }

  async function loadDirectory() {
    if (data || request) return;
    const activePanel = section.querySelector('[role="tabpanel"]:not([hidden])');
    const target = activePanel.id === "panel-people" ? employeeRecord : appRecord;
    target.textContent = "Opening company records…";
    try {
      request = fetch("/company.json");
      const response = await request;
      if (!response.ok) throw new Error();
      data = await response.json();
      for (const team of new Set(data.people.map(person => person.team))) {
        const group = document.createElement("optgroup");
        group.label = team;
        for (const person of data.people.filter(person => person.team === team)) {
          const option = text("option", person.name + " · " + person.role);
          option.value = person.name;
          group.append(option);
        }
        employee.append(group);
      }
      employee.value = "Jules";
      for (const record of data.apps) {
        const button = text("button", "");
        button.type = "button";
        button.dataset.app = record.app;
        button.append(icon(record.icon), text("span", record.app));
        button.addEventListener("click", () => showApp(record));
        appChoices.append(button);
      }
      showEmployee();
      showApp(data.apps[0]);
    } catch {
      for (const target of [employeeRecord, appRecord]) {
        const retry = text("button", "Retry company records", "record-retry");
        retry.addEventListener("click", loadDirectory);
        target.replaceChildren(text("p", "The company records could not be opened."), retry);
      }
    } finally { request = null; }
  }

  employee.addEventListener("change", showEmployee);
  function selectTab(tab) {
    for (const item of tabs) {
      const active = tab === item;
      item.setAttribute("aria-selected", String(active));
      item.tabIndex = active ? 0 : -1;
      document.getElementById(item.getAttribute("aria-controls")).hidden = !active;
    }
    if (tab.id !== "tab-clocks") loadDirectory();
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => selectTab(tab));
    tab.addEventListener("keydown", event => {
      const next = {ArrowRight: (index + 1) % tabs.length, ArrowLeft: (index + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1}[event.key];
      if (next === undefined) return;
      event.preventDefault();
      tabs[next].focus();
      selectTab(tabs[next]);
    });
  });
  const clocks = [...section.querySelectorAll("[data-clock]")];
  const exampleLimit = Number(section.querySelector(".clock-lab").dataset.limitMinutes);
  const clockMinutes = Object.fromEntries(clocks.map(button => {
    const [hour, minute] = button.querySelector("time").dateTime.split(":").map(Number);
    return [button.dataset.clock, hour * 60 + minute];
  }));
  for (const button of clocks) {
    button.addEventListener("click", () => {
      const fromDevice = button.dataset.clock === "device";
      const age = clockMinutes.arrival - clockMinutes[button.dataset.clock];
      for (const clock of clocks) clock.setAttribute("aria-pressed", String(clock === button));
      document.getElementById("clock-result").replaceChildren(
        text("strong", (fromDevice ? "" : "Looks ") + age + " minutes old. "),
        document.createTextNode(fromDevice ?
          "Device time puts the reading " + (age - exampleLimit) + " minute beyond the limit. It is stale." :
          "Arrival time would mark it current even though the reading is already " + (clockMinutes.arrival - clockMinutes.device) + " minutes old."));
    });
  }
})();

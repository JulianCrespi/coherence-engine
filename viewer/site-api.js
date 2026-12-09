"use strict";

window.judgeSite = (() => {
  const hosted = document.querySelector('meta[name="coherence-mode"]')?.content === "pages";
  const routes = {
    "/api/story": ["story", "chapter"],
    "/api/workday": ["workday", "day"],
    "/api/workday-record": ["workday", "day", "record"],
    "/api/organization-roster": ["roster", "day"],
    "/api/view": ["view", "scene", "role"],
  };
  let scenario = "approval_withheld";
  let run = 1;

  function json(data, status = 200) {
    return new Response(JSON.stringify(data), {
      status, headers: {"Content-Type": "application/json"},
    });
  }

  async function north(url, options) {
    const role = url.searchParams.get("role");
    const previous = run;
    let next = scenario;
    let viewpoint = role;
    const change = options?.method === "POST";
    if (change) {
      const action = JSON.parse(options.body);
      viewpoint = action.role;
      if (action.run_id !== String(run)) {
        return json({error: "This replay is out of date. Reload the experiment."}, 409);
      }
      if (action.action === "reset") next = "approval_withheld";
      else if (action.action === "disconnect" && viewpoint === "delivery" &&
          scenario !== "only_rename_edge_missing") next = "only_rename_edge_missing";
      else if (action.action === "restore" && viewpoint === "delivery" &&
          scenario === "only_rename_edge_missing") next = "approval_withheld";
      else if (action.action === "approve" && viewpoint === "operations" &&
          scenario === "approval_withheld") next = "intact_and_approved";
      else return json({error: "This action is unavailable in this replay or viewpoint."}, 409);
    }
    if (!["delivery", "operations", "verifier"].includes(viewpoint)) {
      return json({error: "Unknown North viewpoint."}, 400);
    }
    const snapshot = await fetch(`snapshots/north/${next}/${viewpoint}.json`);
    if (!snapshot.ok) return snapshot;
    const data = await snapshot.json();
    if (previous !== run) return json({error: "This replay is out of date."}, 409);
    if (change) {
      scenario = next;
      run++;
    }
    return json({run_id: String(run), ...data});
  }

  function request(input, options) {
    if (!hosted) return fetch(input, options);
    const url = new URL(input, window.location.href);
    if (url.pathname === "/api/north-control") return north(url, options);
    if (url.pathname === "/api/project-summary" || url.pathname === "/api/north-preview") {
      return fetch(`snapshots/${url.pathname.slice(5)}.json`, options);
    }
    const route = routes[url.pathname];
    if (!route) return Promise.resolve(json({error: "Unknown archived view."}, 404));
    const [directory, ...keys] = route;
    const keysInPath = keys.map(key => url.searchParams.get(key));
    if (keysInPath.some(key => !key || !/^[a-z0-9_-]+$/.test(key))) {
      return Promise.resolve(json({error: "Invalid archived record selection."}, 400));
    }
    return fetch(`snapshots/${directory}/${keysInPath.join("/")}.json`, options);
  }

  return {hosted, request};
})();

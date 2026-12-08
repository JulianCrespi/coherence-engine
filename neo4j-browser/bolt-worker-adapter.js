"use strict";

// Preserve messages posted while the transport module loads.
const asset = new URL(location.href).searchParams.get("asset");
if (!/^bolt-worker-[a-f0-9]+\.js$/.test(asset)) throw new Error("Expected the official Bolt worker.");
const queued = [];
function queue(event) {
  event.stopImmediatePropagation();
  queued.push(event.data);
}
self.addEventListener("message", queue);
import("./connect-archive.js").then(() => {
  importScripts(asset);
  self.removeEventListener("message", queue);
  for (const data of queued) self.dispatchEvent(new MessageEvent("message", {data}));
}).catch(error => {
  setTimeout(() => { throw error; });
});

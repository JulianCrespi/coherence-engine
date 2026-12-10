import {pack, Structure, unpack} from "./packstream.js";

const NativeWebSocket = globalThis.WebSocket;
// Neo4j Browser and its Bolt workers share one in-page, read-only Relate store.
const archiveHost = "archive.coherence.invalid";
const workerAsset = /^bolt-worker-[a-f0-9]+\.js$/;
const buildVersion = new URL(import.meta.url).searchParams.get("v");
const onPage = typeof window !== "undefined";
const channelName = onPage ? crypto.randomUUID() : new URL(location.href).searchParams.get("channel");
const channel = new BroadcastChannel(channelName);
const pending = new Map();

function finish({id, result}) {
  const resolve = pending.get(id);
  pending.delete(id);
  resolve?.(result);
}

let query;
if (onPage) {
  const workerURL = new URL("archive-worker.js", import.meta.url);
  if (buildVersion) workerURL.searchParams.set("v", buildVersion);
  const port = new Worker(workerURL, {type: "module"});
  const remote = new Set();
  const active = new Map();
  const progress = document.querySelector("#archive-progress");
  const mount = document.querySelector("#mount");
  let engineError;
  let archiveReady = false;
  const connection = new MutationObserver(openBrowser);
  connection.observe(mount, {childList: true, subtree: true, characterData: true});
  let connectionTimer;
  function reportProgress(message) {
    progress.textContent = message;
    clearTimeout(connectionTimer);
    connectionTimer = setTimeout(() => {
      const reload = document.createElement("a");
      reload.href = location.href;
      reload.textContent = "Retry";
      progress.replaceChildren(message + " Still waiting. ", reload);
    }, 45000);
  }
  reportProgress("Loading the Aster Harbor archive…");

  function endStartup(error) {
    connection.disconnect();
    clearTimeout(connectionTimer);
    if (error) {
      const reload = document.createElement("a");
      reload.href = location.href;
      reload.textContent = "Reload this tab";
      progress.hidden = false;
      progress.replaceChildren(error + " ", reload);
      return;
    }
    mount.inert = false;
    progress.hidden = true;
  }

  function openBrowser() {
    // The pinned Browser renders this heading after its connection succeeds.
    const connected = Array.from(mount.querySelectorAll("h3")).some(
      heading => heading.textContent === "Connected to Neo4j"
    );
    if (archiveReady && connected) endStartup();
  }
  function deliver(data) {
    clearTimeout(active.get(data.id));
    active.delete(data.id);
    if (remote.delete(data.id)) channel.postMessage(data);
    else finish(data);
  }
  function failEngine(message) {
    if (engineError) return;
    engineError = message;
    port.terminate();
    endStartup(message);
    for (const id of active.keys()) deliver({id, result: {error: message}});
  }
  function queryTimer() {
    return setTimeout(() => {
      failEngine("The archive stopped responding. Reload this tab and try a query with LIMIT.");
    }, 45000);
  }
  function submit(data) {
    if (engineError) {
      deliver({id: data.id, result: {error: engineError}});
      return;
    }
    active.set(data.id, archiveReady ? queryTimer() : null);
    port.postMessage(data);
  }
  port.onmessage = ({data}) => {
    if (data.ready) {
      archiveReady = true;
      for (const id of active.keys()) active.set(id, queryTimer());
      reportProgress("Connecting Neo4j Browser to the read-only archive…");
      openBrowser();
    } else if (data.loaded) {
      reportProgress(data.loaded === data.total ? "Opening the graph in Relate…"
        : `Loading the Aster Harbor archive… ${data.loaded} of ${data.total} files ready.`);
    } else if (data.loadError) failEngine(data.loadError);
    else deliver(data);
  };
  port.onerror = () => failEngine("Relate could not start. Reload this tab to try again.");
  channel.onmessage = ({data}) => {
    if (typeof data.statement !== "string") return;
    remote.add(data.id);
    submit(data);
  };
  query = (statement, parameters, database) => new Promise(resolve => {
    const id = crypto.randomUUID();
    pending.set(id, resolve);
    submit({id, statement, parameters, database});
  });

  // Resolve optional Neo4j discovery locally as well as the Bolt connection.
  const open = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, input, ...args) {
    const url = new URL(input, location.href);
    const destination = url.hostname === archiveHost ? new URL("discovery.json", import.meta.url) : input;
    return open.call(this, method, destination, ...args);
  };
  const NativeWorker = window.Worker;
  window.Worker = new Proxy(NativeWorker, {
    construct(target, args) {
      const uri = new URL(args[0], location.href);
      const asset = uri.pathname.split("/").pop();
      if (uri.origin === location.origin && workerAsset.test(asset)) {
        const wrapper = new URL("bolt-worker-adapter.js", import.meta.url);
        if (buildVersion) wrapper.searchParams.set("v", buildVersion);
        wrapper.searchParams.set("channel", channelName);
        wrapper.searchParams.set("asset", asset);
        return new target(wrapper, args[1]);
      }
      return new target(...args);
    },
  });
} else {
  channel.onmessage = ({data}) => finish(data);
  query = (statement, parameters, database) => new Promise(resolve => {
    const id = crypto.randomUUID();
    pending.set(id, resolve);
    channel.postMessage({id, statement, parameters, database});
  });
}

function valueForBolt(value) {
  if (Array.isArray(value)) return value.map(valueForBolt);
  if (!value || typeof value !== "object") return value;
  if (value.kind === "node" && value.labels) {
    return new Structure(0x4e, value.id, value.labels, valueForBolt(value.properties));
  }
  if (value.kind === "relationship" && value.properties) {
    return new Structure(0x52, value.id, value.start_node, value.end_node, value.type, valueForBolt(value.properties));
  }
  return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, valueForBolt(item)]));
}


function pathForBolt(path) {
  const nodes = [path[0]];
  const relationships = [];
  const sequence = [];
  for (let i = 1; i < path.length; i += 2) {
    const relationship = path[i];
    const nextNode = path[i + 1];
    let relationshipIndex = relationships.findIndex(item => item.id === relationship.id);
    if (relationshipIndex < 0) relationshipIndex = relationships.push(relationship) - 1;
    let nodeIndex = nodes.findIndex(item => item.id === nextNode.id);
    if (nodeIndex < 0) nodeIndex = nodes.push(nextNode) - 1;
    const signedIndex = (relationshipIndex + 1) * (path[i - 1].id === relationship.start_node ? 1 : -1);
    sequence.push(signedIndex, nodeIndex);
  }
  return new Structure(0x50, nodes.map(valueForBolt), relationships.map(relationship =>
    new Structure(0x72, relationship.id, relationship.type, valueForBolt(relationship.properties))), sequence);
}

function planForBolt(node) {
  const args = {Details: node.details};
  if (node.estimated_rows != null) args.EstimatedRows = node.estimated_rows;
  if (node.estimate_provenance) args.EstimateProvenance = node.estimate_provenance;
  const operator = {
    operatorType: node.operator, args, identifiers: node.identifiers, children: node.children.map(planForBolt),
  };
  if (node.actual) {
    args.Rows = operator.rows = node.actual.rows;
    args.DbHits = operator.dbHits = node.actual.db_hits;
    if (node.actual.memory_bytes != null) args.Memory = node.actual.memory_bytes;
  }
  return operator;
}

class ArchiveSocket extends EventTarget {
  constructor(url) {
    super();
    this.url = url;
    this.readyState = NativeWebSocket.CONNECTING;
    this.binaryType = "arraybuffer";
    this.incoming = new Uint8Array();
    this.chunks = [];
    this.processing = Promise.resolve();
    this.handshake = false;
    this.failed = false;
    this.results = [];
    this.bufferedAmount = 0;
    queueMicrotask(() => {
      this.readyState = NativeWebSocket.OPEN;
      this.emit("open", new Event("open"));
    });
  }

  emit(name, event) {
    this.dispatchEvent(event);
    this["on" + name]?.call(this, event);
  }

  send(data) {
    const payload = data instanceof ArrayBuffer ? new Uint8Array(data)
      : new Uint8Array(data.buffer, data.byteOffset, data.byteLength);
    this.processing = this.processing.then(() => this.accept(payload)).catch(error => this.fail(error.message));
  }

  close(code = 1000, reason = "") {
    if (this.readyState === NativeWebSocket.CLOSED) return;
    this.readyState = NativeWebSocket.CLOSED;
    this.emit("close", new CloseEvent("close", {code, reason, wasClean: true}));
  }

  reply(bytes) {
    if (this.readyState === NativeWebSocket.OPEN) {
      this.emit("message", new MessageEvent("message", {data: bytes.buffer}));
    }
  }

  message(tag, ...fields) {
    const bytes = pack(new Structure(tag, ...fields));
    const framed = new Uint8Array(bytes.length + 2 * Math.ceil(bytes.length / 65535) + 2);
    let offset = 0;
    for (let start = 0; start < bytes.length; start += 65535) {
      const chunk = bytes.subarray(start, start + 65535);
      framed[offset++] = chunk.length >> 8;
      framed[offset++] = chunk.length & 255;
      framed.set(chunk, offset);
      offset += chunk.length;
    }
    this.reply(framed);
  }

  fail(message) {
    this.failed = true;
    this.message(0x7f, {code: "Neo.ClientError.Statement.ExecutionFailed", message});
  }

  async accept(bytes) {
    if (!this.handshake) {
      if (bytes.length !== 20 || new DataView(bytes.buffer, bytes.byteOffset).getUint32(0) !== 0x6060b017) {
        this.close(1002, "Invalid Bolt handshake");
        return;
      }
      const offers = [4, 8, 12, 16].map(i => bytes.subarray(i, i + 4));
      const supported = offers.some(([, range, minor, major]) => major === 4 && minor >= 4 && minor - range <= 4);
      this.handshake = supported;
      this.reply(supported ? Uint8Array.of(0, 0, 4, 4) : new Uint8Array(4));
      if (!supported) this.close(1002, "Bolt 4.4 is unavailable");
      return;
    }
    const existing = this.incoming;
    this.incoming = new Uint8Array(existing.length + bytes.length);
    this.incoming.set(existing);
    this.incoming.set(bytes, existing.length);
    while (this.incoming.length >= 2) {
      const width = this.incoming[0] * 256 + this.incoming[1];
      if (this.incoming.length < width + 2) return;
      if (width) this.chunks.push(this.incoming.subarray(2, width + 2));
      this.incoming = this.incoming.subarray(width + 2);
      if (width === 0 && this.chunks.length) {
        const packet = new Uint8Array(this.chunks.reduce((size, chunk) => size + chunk.length, 0));
        let shift = 0;
        for (const chunk of this.chunks) {
          packet.set(chunk, shift);
          shift += chunk.length;
        }
        this.chunks = [];
        await this.handle(unpack(packet));
      }
    }
  }

  async handle({tag, fields}) {
    if (tag === 0x02) { this.close(); return; } // GOODBYE
    if (tag === 0x0f) { // RESET
      this.results = [];
      this.database = undefined;
      this.resultSummary = undefined;
      this.failed = false;
      this.message(0x70, {});
      return;
    }
    if (this.failed) { this.message(0x7e); return; }
    if (tag === 0x01) { // HELLO
      this.message(0x70, {server: "Neo4j/5.26.0", connection_id: "relate-archive"});
    } else if (tag === 0x10) { // RUN
      const [statement, parameters, metadata] = fields;
      const db = metadata.db || this.database || "neo4j";
      const result = await query(statement, parameters, db);
      if (result.error) { this.fail(result.error); return; }
      this.results = result.rows.map(row => result.columns.map((column, index) => {
        const value = row[column];
        return value && result.columnTypes[index] === "PATH" ? pathForBolt(value) : valueForBolt(value);
      }));
      this.resultSummary = {type: "r", t_last: 0, db};
      if (result.notifications?.length) {
        this.resultSummary.notifications = result.notifications.map(({code, title, description, remedy, severity, category}) => ({
          code, title, severity, category, description: remedy ? description + " " + remedy : description,
        }));
      }
      if (result.plan?.schema === "relate.plan/v1" && result.plan.root) {
        const plan = planForBolt(result.plan.root);
        plan.args.version = "unreported by WASM";
        plan.args.planner = "Relate";
        plan.args.runtime = "Relate WASM";
        this.resultSummary[result.plan.profiled ? "profile" : "plan"] = plan;
      }
      this.message(0x70, {fields: result.columns, t_first: Math.round(result.elapsed_ms || 0)});
    } else if (tag === 0x3f || tag === 0x2f) { // PULL / DISCARD
      const {n = -1} = fields[0] || {};
      const rows = this.results.splice(0, n === -1 ? this.results.length : n);
      if (tag === 0x3f) for (const row of rows) this.message(0x71, row);
      this.message(0x70, this.results.length ? {has_more: true} : this.resultSummary);
    } else if (tag === 0x11) { // BEGIN
      this.database = fields[0].db;
      this.message(0x70, {});
    } else if (tag === 0x12 || tag === 0x13) { // COMMIT / ROLLBACK
      this.database = undefined;
      this.message(0x70, {});
    } else this.fail("This Bolt operation is unavailable on the read-only archive.");
  }
}

globalThis.WebSocket = new Proxy(NativeWebSocket, {
  construct(_target, args) {
    if (new URL(args[0]).hostname !== archiveHost) {
      throw new DOMException("This Browser session is for the Aster Harbor archive.", "SecurityError");
    }
    return new ArchiveSocket(args[0]);
  },
});

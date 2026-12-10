import init, {RelateDb} from "./relate/relate.js";
import {loadSlots} from "./archive-slots.js";

const MAX_ROWS = 1000;

async function archiveFile(name) {
  const response = await fetch(name);
  if (!response.ok) throw new Error("The archive snapshot could not load.");
  const stream = response.body.pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

async function loadArchive() {
  const names = ["catalog.gz", "slot-00.gz", "slot-01.gz", "slot-02.gz", "slot-03.gz"];
  let loaded = 0;
  const parts = names.map(async name => {
    const bytes = await archiveFile(name);
    postMessage({loaded: ++loaded, total: names.length});
    return bytes;
  });
  const [files] = await Promise.all([Promise.all(parts), init()]);
  loadSlots(files);
  const archive = await RelateDb.open("opfs://aster-harbor", true);
  postMessage({ready: true});
  return archive;
}

const archive = loadArchive().catch(error => {
  postMessage({loadError: "The read-only Relate archive could not open. " + error.message});
  return null;
});

self.onmessage = async ({data: {id, statement, parameters, database}}) => {
  try {
    const graph = await archive;
    if (!graph) return;
    // Relate exposes the work graph in neo4j. Neo4j Browser also reads catalog metadata.
    if (database && database !== "neo4j" && database !== "system") {
      throw new Error("Select the neo4j archive database.");
    }
    // WASM executes on one connection. Carry the Bolt session's catalog selection into Cypher.
    const query = database === "system" ? "USE system\n" + statement : statement;
    const result = JSON.parse(graph.execute(query, JSON.stringify(parameters)));
    if (result.rows?.length > MAX_ROWS) {
      throw new Error("This browser result exceeds 1,000 rows. Add LIMIT or aggregate the results.");
    }
    postMessage({id, result});
  } catch (error) {
    postMessage({id, result: {error: error.message}});
  }
};

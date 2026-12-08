import "./connect-archive.js";
const assets = ["ui-libs-4674623a1e035e8e7b5f.bundle.js", "cypher-editor-4674623a1e035e8e7b5f.bundle.js", "vendor-4674623a1e035e8e7b5f.bundle.js", "app-4674623a1e035e8e7b5f.js"];
for (const source of assets) {
  const script = document.createElement("script");
  script.src = source;
  script.async = false;
  document.body.append(script);
}

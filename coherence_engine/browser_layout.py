"""Install manual node placement in the pinned Browser 2025.8.0 JavaScript distribution."""

from difflib import unified_diff
from hashlib import sha256
from pathlib import Path


BROWSER_APP = "app-4674623a1e035e8e7b5f.js"
LAYOUT_VERSION = "manual-placement-plan-1"
APP_SHA256 = "1f18c0be046d5d28ffa13ce9434857f8ecdedeb34eed5c9c744db56affeb46fb"
ASSETS = Path(__file__).resolve().parents[1] / "viewer" / "hosted-browser"


def apply_manual_placement(app):
    """Adapt mouse gestures and query-plan counters in the pinned Browser distribution."""
    if sha256(app).hexdigest() != APP_SHA256:
        raise ValueError("The manual-placement patch requires the pinned Neo4j Browser 2025.8.0 app.")
    bind = b".call(c.nodeEventHandlers,this.trigger,this.forceSimulation.simulation)"
    app = app.replace(bind, bind[:-1] + b",this.render.bind(this))", 1)
    start = app.index(b"t.nodeEventHandlers=(e,t,n)=>")
    end = app.index(b'.on("mouseover"', start)
    # Keep the Browser's existing D3 selection, mouse, click, and double-click bindings.
    # Insert the maintained handler into this module without adding a runtime dependency.
    source = (ASSETS / "manual-node-placement.js").read_bytes()
    function = source[source.index(b"function manualNodePlacement"):].strip()
    adapter = (b't.nodeEventHandlers=(e,t,n,render)=>{return e.call((0,r.drag)().on("start",('
               + function + b')(n,render)))')
    app = app[:start] + adapter + app[end:]
    return normalize_plan_counters(app)


def normalize_plan_counters(app):
    """Convert integer plan metrics before the pinned chart adds or scales them."""
    start = app.index(b"r=e=>{var t,n,i,o,s,a,l,u;return{operatorType:e.operatorType,DbHits:")
    end = app.index(b"identifiers:e.identifiers", start)
    counters = (b"r=e=>{const hits=e.arguments?.DbHits??e.dbHits,rows=e.arguments?.Rows??e.rows;"
                b"return{operatorType:e.operatorType,DbHits:hits==null?hits:Number(hits),"
                b"Rows:rows==null?rows:Number(rows),")
    app = app[:start] + counters + app[end:]
    arguments = b"const m=e=>{const t={...e};return t.PageCacheHits&&"
    if app.count(arguments) != 1:
        raise ValueError("Could not locate the pinned Browser chart's plan arguments.")
    return app.replace(arguments, b"const m=e=>{const t={...e};"
                       b"if(t.EstimatedRows!=null)t.EstimatedRows=Number(t.EstimatedRows);"
                       b"return t.PageCacheHits&&")

def corresponding_source_patch():
    """Include the same gesture function used in the deployed Browser in the GPL source delta."""
    name = "manual-node-placement.js"
    destination = "b/src/neo4j-arc/graph-visualization/GraphVisualizer/Graph/visualization/" + name
    function = (ASSETS / name).read_text(encoding="utf-8").splitlines(keepends=True)
    add_function = unified_diff([], function, fromfile="/dev/null", tofile=destination)
    return ((ASSETS / "manual-node-placement.patch").read_text(encoding="utf-8")
            + "".join(add_function) + (ASSETS / "query-plan.patch").read_text(encoding="utf-8"))

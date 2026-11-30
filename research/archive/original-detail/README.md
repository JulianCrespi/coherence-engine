# Archived Aster Harbor graph detail

Open [the local archive](http://127.0.0.1:8768/#relate) and select **Open detailed graph**.
The detail view labels the 489 audited business nodes and 748 directed relationships at the final archive scope.
Use **All visible relationships** to read every connection in a table, or select a node to inspect its connections.
Use **Styling** to change node size, color, relationship labels, and node type order.
The viewer saves these settings in the browser.

**Filter by person** reads every direct native relationship touching the selected person within the chosen time scope.
It shows both directions and all matching neighbors.
The person menu uses canonical identities available at the selected cutoff.
Earlier records can appear as context for a relationship dated inside the selected window.

**Embedded passages** lists stored Jina v3 evidence passages and their dimensions.
Select a passage and click **Read stored vector** to read all 256 values from the pinned native generation.
The reader checks recorded-time eligibility and rejects a stale archive generation.
The native neighborhood shows vector availability for the selected node.
The [archive audit](../AUDIT.md) describes the boundary between business work and archival evidence.

## Maintenance

This folder contains the detail assets and integration patch for the archived OrgForge viewer.
Use the operator's verified backup of the existing viewer as the patch base.
Apply `integration.patch` with `patch -p1` in a staging copy of that viewer.
Copy `archive_detail.py` and the three `graph-detail.*` assets next to the viewer's `serve.py`.
Stage the viewer next to the same read-only archive and corpus, as the original server expects sibling paths.

Set `ASTER_PUPPETEER` to the local Puppeteer module and run `node verify-detail.cjs PORT` against the staged server.
Then repeat against the served loopback port.
The check compares all 16 person neighborhoods with the complete native graph.
It also checks the native entry point, styling persistence, vector dimensions, future visibility, and generation mismatch.

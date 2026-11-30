"""Render a selected neighborhood from the native Relate database."""

import json
import sys

import relate

from publication import database_path

from relate.viz import render_html, to_visualization_graph


def render(selection):
    with relate.connect(str(database_path(selection.get("generation"))), read_only=True) as connection:
        rows = connection.execute(
            "UNWIND $nodes AS key MATCH (n:KGNode {id:key}) RETURN n",
            {"nodes": selection["nodes"]},
        ).fetchall()
        if selection["edges"]:
            rows.extend(connection.execute(
                "UNWIND $nodes AS key MATCH (a:KGNode {id:key})-[r]->(b) "
                "WHERE r.id IN $edges RETURN a,r,b",
                {"nodes": selection["nodes"], "edges": selection["edges"]},
            ).fetchall())
    graph = to_visualization_graph(rows)
    for items, days in ((graph.nodes, selection.get("tie_days", {})),
                        (graph.relationships, selection.get("endpoint_days", {}))):
        for item in items:
            item.properties.pop("jina_vec_v3", None)
            if item.properties.get("id") in days:
                item.properties["day"] = days[item.properties["id"]]
    html = render_html(graph, height="470px", width="100%").data
    storage = """<script>
for (const name of ['localStorage', 'sessionStorage']) {
    const values = new Map();
    const storage = {
        getItem: key => values.get(String(key)) ?? null,
        setItem: (key, value) => values.set(String(key), String(value)),
        removeItem: key => values.delete(String(key)),
        clear: () => values.clear(),
        key: index => Array.from(values.keys())[index] ?? null,
        get length() { return values.size; }
    };
    try { void window[name].length; }
    catch { Object.defineProperty(window, name, { value: storage }); }
}
</script>"""
    return html.replace("<head>", "<head>" + storage, 1)


if __name__ == "__main__":
    sys.stdout.write(render(json.load(sys.stdin)))

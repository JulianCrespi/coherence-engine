"""Read named business work and passage embeddings from the audited archive."""

from archive_graph import atlas_view, known_day, native_graph, reviewed_policy, window, worker


def read_detail(path, archive, option, *, vector=False):
    day = int(option("day", "20"))
    scope = option("scope", "archive")
    if not 1 <= day <= len(archive.dates) or scope not in {"archive", "all", "month", "week", "new"}:
        raise ValueError("Select a valid day and time scope.")
    if not vector:
        person = option("person")
        if len(person) > 300:
            raise ValueError("Select a valid person.")
        return atlas_view(path, archive, day, scope, perspective="archive" if person else "work",
                          detail=True, person=person)

    key = option("id")
    if not 1 <= len(key) <= 300:
        raise ValueError("Select a valid node.")
    node = next((item for item in native_graph(path)["nodes"] if item["id"] == key), None)
    begin, end, _, _ = window(archive.dates, day, scope)
    policy = reviewed_policy(path, archive.generation)
    if option("generation") != archive.generation:
        raise ValueError("The archive changed. Reload the graph and retry.")
    known = known_day(node, archive, policy["node_visibility"]) if node else end + 1
    if known < begin and option("person"):
        neighborhood = atlas_view(path, archive, day, scope, detail=True, person=option("person"))
        if any(row["id"] == key for row in neighborhood["nodes"]):
            begin = known
    if not begin <= known <= end:
        raise LookupError("This node is unavailable in the selected time scope.")
    dimensions = node["embedding_dimensions"]
    values = worker(path, {"mode": "vector", "id": key}, timeout=10)["vector"] if dimensions else None
    if dimensions and (not isinstance(values, list) or len(values) != dimensions):
        raise ValueError("The stored vector differs from the archive inventory.")
    return {"id": key, "generation": archive.generation, "kind": node["kind"],
            "model": "Jina v3" if dimensions else None, "dimensions": dimensions, "vector": values}

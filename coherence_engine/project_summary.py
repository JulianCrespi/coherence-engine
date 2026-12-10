"""Read Home and graph metrics from the verified archive and startup graph."""

import relate


RECURRENCE_REPORTS = [
    "observation:slack:slack/channels/incidents/2026-11-09.json:1:6a3db251b422eee7",
    "observation:slack:slack/channels/incidents/2026-11-25.json:0:afb6fc9b5a6ad5a8",
]


def read_project_summary(activity, roster, story):
    metrics = {**activity.totals(), **roster.population()}
    with relate.connect(str(story.native_store()), read_only=True) as graph:
        for statement in (
            "MATCH (n) RETURN count(n) AS nodes, count(DISTINCT n.kind) AS node_kinds",
            "MATCH ()-[r]->() RETURN count(r) AS relationships, count(DISTINCT type(r)) AS relationship_types",
            "MATCH (n:Observation) RETURN count(n) AS observations",
            "MATCH (n:Observation)-[:EVIDENCED_BY]->(e:Evidence) "
            "RETURN count(DISTINCT n) AS sourced_observations, count(DISTINCT e) AS evidence_sources",
            "MATCH (c:CommunitySummary) OPTIONAL MATCH (n)-[:IN_COMMUNITY]->(c) "
            "RETURN count(DISTINCT c) AS communities, count(DISTINCT n) AS community_members",
            "MATCH (n:EmbeddedPassage) RETURN size(n.jina_vec_v3) AS dimensions, count(n) AS embedded_passages",
        ):
            metrics.update(graph.execute(statement).single().data())
        metrics["community_groups"] = graph.execute(
            "MATCH (c:CommunitySummary) OPTIONAL MATCH (m)-[:IN_COMMUNITY]->(c) "
            "RETURN c.id AS id, c.name AS name, "
            "count(DISTINCT CASE WHEN NOT m:Concept THEN m END) AS records, "
            "count(DISTINCT CASE WHEN m:Concept THEN m END) AS concepts "
            "ORDER BY records + concepts DESC, id"
        ).data()
        reports = graph.execute(
            "MATCH (n:EmbeddedPassage) WHERE n.id IN $ids "
            "RETURN n.jina_vec_v3 AS vector ORDER BY n.id",
            {"ids": RECURRENCE_REPORTS},
        ).data()
        vectors = [row["vector"] for row in reports]
        if len(vectors) != len(RECURRENCE_REPORTS) or any(len(v) != metrics["dimensions"] for v in vectors):
            raise ValueError("Incomplete recurrence report embeddings")
        metrics["recurrence_vectors"] = vectors
    return metrics

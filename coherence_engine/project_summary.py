"""Read Home and graph metrics from the verified archive and startup graph."""

import relate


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
    return metrics

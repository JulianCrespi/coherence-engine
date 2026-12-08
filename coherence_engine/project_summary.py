"""Read the judge Home metrics from the verified archive and startup graph."""

import relate


def read_project_summary(activity, roster, story):
    metrics = {**activity.totals(), **roster.population()}
    with relate.connect(str(story.native_store()), read_only=True) as graph:
        metrics["relationships"] = graph.execute(
            "MATCH ()-[r]->() RETURN count(r) AS total"
        ).single()["total"]
        for key, label in (
            ("nodes", ""), ("observations", ":Observation"),
            ("communities", ":CommunitySummary"), ("embedded_passages", ":EmbeddedPassage"),
        ):
            metrics[key] = graph.execute(f"MATCH (n{label}) RETURN count(n) AS total").single()["total"]
    return metrics

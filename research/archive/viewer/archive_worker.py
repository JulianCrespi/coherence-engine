"""Read the fictional archive through the native Relate driver."""

from contextlib import closing
import json
from pathlib import Path
import re
import sys

import relate

MAX_QUERY = 12000
RESULT_LIMIT = 100
READ_START = {"MATCH", "OPTIONAL", "WITH", "RETURN", "UNWIND"}
FORBIDDEN = {
    "ALTER", "ATTACH", "CALL", "COPY", "CREATE", "DELETE", "DETACH", "DROP", "EXPORT",
    "FOREACH", "IMPORT", "INSTALL", "LOAD", "MERGE", "REMOVE", "RESET", "SET", "UPDATE",
    "USE", "VACUUM", "WRITE", "DBMS", "PROFILE", "TRANSACTION",
}
TOKEN = re.compile(r""" '(?:[^'\\]|\\.)*' | "(?:[^"\\]|\\.)*" | `(?:[^`]|``)*` | [A-Za-z_][A-Za-z_0-9]* | \s+ | . """, re.X | re.S)
FORBIDDEN_SYMBOLS = {"'", '"', "`"}
READ_CALLS = {
    "ALL", "AND", "ANY", "AS", "AVG", "CASE", "CEIL", "COALESCE", "COLLECT", "CONTAINS",
    "COUNT", "DISTINCT", "ELEMENTID", "ELSE", "ENDS", "EXISTS", "FLOOR", "HEAD", "ID", "IN",
    "IS", "KEYS", "LABELS", "LAST", "LEFT", "LENGTH", "LIMIT", "MATCH", "MAX", "MIN", "NODES",
    "NONE", "NOT", "OPTIONAL", "OR", "PROPERTIES", "RELATIONSHIPS", "REPLACE", "RETURN",
    "RIGHT", "ROUND", "SHORTESTPATH", "SINGLE", "SIZE", "SKIP", "SPLIT", "STARTS", "SUBSTRING",
    "SUM", "THEN", "TOBOOLEAN", "TOFLOAT", "TOINTEGER", "TOLOWER", "TOSTRING", "TOUPPER",
    "TRIM", "TYPE", "UNWIND", "WHEN", "WHERE", "WITH",
}


def admitted_query(text):
    if not isinstance(text, str) or not 0 < len(text.strip()) <= MAX_QUERY:
        raise ValueError("Enter a Cypher query of up to 12,000 characters.")
    statement = text.strip().removesuffix(";").rstrip()
    tokens = [match.group() for match in TOKEN.finditer(statement) if not match.group().isspace()]
    words = {token.upper() for token in tokens if token[0].isalpha()}
    if (not tokens or tokens[0].upper() not in READ_START or words & FORBIDDEN
            or any(token in FORBIDDEN_SYMBOLS or token == ";" for token in tokens)
            or any(pair in {("/", "/"), ("/", "*")} for pair in zip(tokens, tokens[1:]))):
        raise ValueError("Enter one read-only Cypher query. Comments, procedures and writes are unavailable.")
    for previous, following in zip(tokens, tokens[1:]):
        if following == "(" and (previous[0].isalpha() or previous[0] in "_`") and previous.upper() not in READ_CALLS:
            raise ValueError("The local archive supports common read-only Cypher functions.")
    return statement


def overview(connection):
    nodes = connection.execute(
        "MATCH (n) RETURN n.id AS id, n.kind AS kind, n.name AS name, "
        "n.day AS day, n.recorded_at AS recorded_at, size(n.jina_vec_v3) AS embedding_dimensions"
    ).fetchall()
    edges = connection.execute(
        "MATCH (a)-[r]->(b) RETURN a.id AS source,b.id AS target,"
        "type(r) AS kind,r.day AS day"
    ).fetchall()
    if len({row["id"] for row in nodes}) != len(nodes):
        raise ValueError("Native archive node identity is not unique.")
    return {"nodes": nodes, "edges": edges}


def display(value, depth=0):
    if depth == 5:
        return "…"
    if isinstance(value, dict):
        return {key: display(item, depth + 1) for key, item in list(value.items())[:40]
                if key != "jina_vec_v3"}
    if isinstance(value, (list, tuple)):
        return [display(item, depth + 1) for item in value[:30]]
    if isinstance(value, str):
        return value[:1500] + ("…" if len(value) > 1500 else "")
    return value


def run(connection, payload):
    if payload["mode"] == "overview":
        return overview(connection)
    if payload["mode"] == "vector":
        with closing(connection.execute(
            "MATCH (n {id: $id}) RETURN n.jina_vec_v3 AS vector", {"id": payload["id"]}
        )) as result:
            rows = result.fetchall()
        return {"vector": rows[0]["vector"] if len(rows) == 1 else None}
    statement = admitted_query(payload.get("query"))
    parameters = {value: payload[value] for value in ("from_day", "through_day")
                  if f"${value}" in statement}
    with closing(connection.execute(statement, parameters)) as result:
        rows = result.fetchmany(RESULT_LIMIT + 1)
        return {"columns": result.columns, "rows": [display(row) for row in rows[:RESULT_LIMIT]],
                "truncated": len(rows) > RESULT_LIMIT}


def main():
    payload = json.load(sys.stdin)
    try:
        with relate.connect(str(Path(sys.argv[1])), read_only=True) as connection:
            response = run(connection, payload)
        print(json.dumps(response, default=str))
    except (ValueError, RuntimeError) as error:
        print(json.dumps({"error": str(error)[:600]}))


if __name__ == "__main__":
    main()

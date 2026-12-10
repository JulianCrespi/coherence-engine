"use strict";

window.archiveQuestions = {
  recurrence: {
    title: "Did ENG-110 recur?",
    summary: "Find the closest match to Imani’s report, then check whether Jira links the two tickets as a recurrence.",
    statement: `MATCH (seed:EmbeddedPassage {id: 'observation:slack:slack/channels/incidents/2026-11-09.json:1:6a3db251b422eee7'})
CALL db.index.vector.queryNodes('aster_jina_v3', 6, seed.jina_vec_v3)
YIELD node, score
WHERE node.id <> seed.id
WITH seed, node, score ORDER BY score DESC LIMIT 1
MATCH trail = (seed)-[:REFERS_TO_RECORD]->(first:JiraIssue)
    <-[:DECLARED_RECURRENCE_OF]-(second:JiraIssue)
    <-[:REFERS_TO_RECORD]-(node)
RETURN first.native_id AS original, second.native_id AS recurrence,
       round(score, 4) AS similarity, trail`,
  },
  local: {
    title: "Did the ENG-124 replay pass?",
    summary: "Follow ENG-124 to the latest comment, its author and the original Jira entry. This checks the local test report.",
    statement: `MATCH (issue:JiraIssue {native_id: 'ENG-124'})
      -[:HAS_OBSERVATION]->(comment:Comment)
      -[:EVIDENCED_BY]->(source:Evidence)
MATCH (author:Person)-[:AUTHORED]->(comment)
RETURN comment.recorded_at AS recorded, author.name AS author,
       comment.text AS result, source.id AS citation
ORDER BY recorded DESC LIMIT 1`,
  },
  global: {
    title: "Where does ENG-124 appear?",
    summary: "Count day-20 passages mentioning ENG-124 in each Leiden group. Include Slack threads and return up to four source references per group.",
    statement: `MATCH (g:CommunitySummary {day: 20})<-[:IN_COMMUNITY]-(member)
      <-[:PART_OF*0..1]-(work)-[:HAS_OBSERVATION]->(p)
      -[:EVIDENCED_BY]->(source:Evidence)
WHERE p.visibility = 'corpus' AND p.status = 'source_statement'
  AND p.text =~ '(?is).*(^|[^a-z0-9_-])ENG-124([^a-z0-9_-]|$).*'
WITH g, p, source ORDER BY p.id DESC
RETURN g.id AS id, g.name AS topic, count(DISTINCT p) AS matches,
       collect(source.id)[..4] AS citations
ORDER BY matches DESC, id`,
  },
  incident: {
    title: "Which ticket follows Imani’s report?",
    summary: "Follow a typed link from Imani’s Slack report to the Jira ticket.",
    statement: "MATCH (report:KGNode {id: 'observation:slack:slack/channels/incidents/2026-11-09.json:1:6a3db251b422eee7'})\n" +
      "      -[r:REFERS_TO_RECORD]->(ticket:KGNode {id: 'record:jira/ENG-110.json'})\n" +
      "RETURN report, r, ticket",
  },
  jules: {
    title: "Which records connect to Jules?",
    summary: "Explore 60 links around Jules, the engineer investigating delayed readings.",
    statement: "MATCH (j:KGNode {id: 'person:Jules'})-[r]-(record)\nRETURN j, r, record LIMIT 60",
  },
  source: {
    title: "What supports Jules’s freshness guidance?",
    summary: "Follow three relationships from Jules to the source passage in Confluence.",
    statement: `MATCH (author:KGNode {id: 'person:Jules'})-[wrote:AUTHORED]->
    (note:KGNode {id: 'record:confluence/general/CONF-ENG-001.md'})
    -[contains:HAS_OBSERVATION]->(claim)-[cites:EVIDENCED_BY]->
    (passage:KGNode {id: 'source:corpus/confluence/general/CONF-ENG-001.md#L14'})
RETURN author, wrote, note, contains, claim, cites, passage
LIMIT 8`,
  },
  handoff: {
    title: "Who took the Flint Pier handoff?",
    summary: "Match each handoff decision to the person who made it in the meeting.",
    statement: `MATCH (meeting:KGNode {id: 'meeting:zoom_2026-11-26_187708b0'})
    -[:HAS_OBSERVATION]->(remark)<-[:SAID]-(person)
WHERE remark.id IN [
  'observation:meeting:zoom_2026-11-26_187708b0:3ad71988931ea1f0',
  'observation:meeting:zoom_2026-11-26_187708b0:70fc24d06178b8b0',
  'observation:meeting:zoom_2026-11-26_187708b0:f8ec0e35fee24c8b'
]
RETURN person.name AS speaker, remark.text AS passage
ORDER BY speaker
LIMIT 3`,
  },
  whole: {
    title: "Which relationships occur most often?",
    summary: "Count every relationship in the archive and rank the types by frequency.",
    statement: "MATCH ()-[r]->()\nRETURN type(r) AS relationship, count(*) AS records\nORDER BY records DESC",
  },
  topics: {
    title: "Which topics connect these records?",
    summary: "Count the 435 records and 8 concepts grouped by Leiden after day 20.",
    statement: "MATCH (group:CommunitySummary)\nOPTIONAL MATCH (member)-[:IN_COMMUNITY]->(group)\n" +
      "RETURN group.id AS id, group.name AS topic, count(member) AS members\nORDER BY members DESC, topic, id",
  },
  properties: {
    title: "What does ENG-110 store?",
    summary: "Inspect the Jira record’s labels, property names, data types and values.",
    statement: `MATCH (ticket:JiraIssue {id: 'record:jira/ENG-110.json'})
UNWIND keys(ticket) AS property
RETURN labels(ticket) AS labels, property,
       valueType(ticket[property]) AS dataType, ticket[property] AS value
ORDER BY property`,
  },
  neighbors: {
    title: "Which reports resemble Imani’s?",
    summary: "Use Imani’s Jina v3 embedding to find the five most similar passages.",
    statement: `MATCH (seed:EmbeddedPassage {id: 'observation:slack:slack/channels/incidents/2026-11-09.json:1:6a3db251b422eee7'})
CALL db.index.vector.queryNodes('aster_jina_v3', 6, seed.jina_vec_v3)
YIELD node, score
WHERE node.id <> seed.id
RETURN round(score, 4) AS similarity, split(node.text, '. ')[0] AS passage,
       replace(node.source, 'aster-harbor-four-weeks/corpus/', '') AS source
ORDER BY similarity DESC
LIMIT 5`,
  },
  indexes: {
    title: "Which properties are indexed?",
    summary: "Inspect the vector index for embedded passages and the range index for graph IDs.",
    statement: `SHOW INDEXES YIELD name, type, state, labelsOrTypes, properties
WHERE type <> 'LOOKUP'
RETURN name, type, state, labelsOrTypes, properties`,
  },
};

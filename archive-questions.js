"use strict";

window.archiveQuestions = {
  incident: {
    title: "Which ticket follows Imani’s report?",
    summary: "Follow Imani’s report of a delayed sensor reading to the Jira issue it references.",
    statement: "MATCH (report:KGNode {id: 'observation:slack:slack/channels/incidents/2026-11-09.json:1:6a3db251b422eee7'})\n" +
      "      -[r:REFERS_TO_RECORD]->(ticket:KGNode {id: 'record:jira/ENG-110.json'})\n" +
      "RETURN report, r, ticket",
  },
  jules: {
    title: "Which records connect to Jules?",
    summary: "See up to 60 links around the reliability engineer investigating replayed temperature readings.",
    statement: "MATCH (j:KGNode {id: 'person:Jules'})-[r]-(record)\nRETURN j, r, record LIMIT 60",
  },
  source: {
    title: "What supports Jules’s freshness guidance?",
    summary: "Follow the author, Confluence note, recorded claim and source passage for the outage-recovery guidance.",
    statement: `MATCH (author:KGNode {id: 'person:Jules'})-[wrote:AUTHORED]->
    (note:KGNode {id: 'record:confluence/general/CONF-ENG-001.md'})
    -[contains:HAS_OBSERVATION]->(claim)-[cites:EVIDENCED_BY]->
    (passage:KGNode {id: 'source:corpus/confluence/general/CONF-ENG-001.md#L14'})
RETURN author, wrote, note, contains, claim, cites, passage
LIMIT 8`,
  },
  handoff: {
    title: "Who took the Flint Pier handoff?",
    summary: "Read three attributed meeting statements. Jules accepts the case and Imani takes the timestamp and renewal checks.",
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
    summary: "Find clusters of related work and count the records assigned to each topic.",
    statement: "MATCH (group:CommunitySummary)\nOPTIONAL MATCH (record)-[:IN_COMMUNITY]->(group)\n" +
      "RETURN group.id AS id, group.name AS topic, count(record) AS records\nORDER BY records DESC, topic",
  },
};

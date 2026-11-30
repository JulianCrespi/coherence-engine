# What happened at Aster Harbor

Aster Harbor completed four simulated weeks. Teams developed a shared distinction between a reading arriving and a reading being current. Flint Pier’s exact freshness rule still needed verification at the last checkpoint. [Live story](http://127.0.0.1:8768/) · [Relationship graph](http://127.0.0.1:8768/#graph)

## The story

1. **Commercial pressure exposed a gap in what teams knew.** Orchard Span wanted wording it could use in shift reports. Teo offered to find the signed clause, and Imani kept the current label on hold until they confirmed the cutoff. Ren recorded the question and created an assigned follow-up. Day 5 Slack · Ren’s design record · PROD-107
2. **The roster changed and the work moved.** Bram left on Day 7, and Ava left on Day 13. The simulator recorded three ticket reassignments for Bram and one for Ava. It rerouted each former owner’s escalation path to Imani through the relevant team lead. Talia and Emil joined on Days 9 and 15. At Talia’s first checkpoint, 15 new ties connected her to people and outside contacts. Staffing verification · Native event ledger
3. **Fixes landed while the underlying issue recurred.** The run opened three timestamp-related incidents. It resolved ENG-110 on Day 10 and ENG-117 on Day 16. ENG-124 ended in review. Commercial’s Flint Pier draft spoke of a signed device-time limit. Engineering’s final design still assigned Jules to verify the cutoff and whether equality counts. It kept the customer freshness claim open. Incident tickets · Commercial draft · Final Engineering review

The saved network rose from 70 to 78 total ties. It held 62 internal cross-team ties at both endpoints. The mean weight of those cross-team ties rose from 3.50 to 23.68. OrgForge initializes internal ties and changes their weights through simulated interactions and decay. The final contract question shows what those weights alone cannot establish. [Per-day graph measurements](verification.json)

[Relate alignment review](../aster-harbor-alignment-review/ALIGNMENT.md)
follows the decisions and handoffs through the completed records.
[Improvements and next tests](../../../pilots/orgforge-four-weeks/IMPROVEMENTS.md) links maintenance and evaluation.

## Verification

Twenty checkpoint dates and 20 daily summaries matched the frozen business calendar. MongoDB recorded all four scheduled staffing events and all eight departments appeared in daily summaries. The archive preserves 1,182 native events and 396 hash-verified files. The run recorded 948 successful GPT-6.2 Sol Low calls and zero unexpected model tool events. [Verification receipt](verification.json) · [Launch and prior denial receipts](../orgforge-launch-receipt.md)

The native collector matched 92 Jira records, 983 Slack messages, and 50 design events. Supplemental checks matched all 61 Confluence files and 28 Zoom transcripts. The three Datadog alert records match incident opening and resolution dates. The 9,600 time-series rows carry interpolation provenance. Two invoices match the two simulated customer accounts. The survey summary reports zero responses. Native collector receipt · Direct export checks

The original collector reported two flags. It counted the historical Vale and Veda departures against the four scheduled staffing changes. It also expected Zendesk files. MongoDB confirmed zero Zendesk tickets and comments. The supplemental verification resolves both flags and preserves the original receipt. Staffing verification · [Verification receipt](verification.json)

Salesforce’s three JSON exports omit the internal `_seq` field. The remaining fields match MongoDB. PR-103’s export still marks changes requested after the database cleared that flag. The native work path updates the MongoDB PR without rewriting its export. Seven email filenames retained one version each, while MongoDB stored two versions at each path. The retained database supplement includes the affected records and all 78 email rows. Read the original corpus for the emitted files and the database supplement for final persisted state. Database supplement · Native work path

Some event timestamps fall after their assigned simulation day. The story viewer preserves both labels. Use the recorded timestamp when assessing what a participant could have known by a given cutoff.

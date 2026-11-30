# Paired Aster Harbor evaluator admission

The adapter checks exact timestamps and witness types before admitting a
daily scorecard. It uses the frozen comparator for case coverage, ambiguity,
trace coherence, and paired differences. Keep each grade and witness catalog
in the evaluator store.

## Preflight audit

The previous comparator checks the local calendar date of each locator.
A source recorded after an intraday cutoff can therefore pass. A generic
locator can also support a grade marked verified. Its existing tests cover
future dates, denominators, replay, and late recovery across days.

| Failure tested | Required behavior |
| --- | --- |
| A source arrives on the right day after the cutoff | Refuse the grade, including an equivalent timestamp in a different offset. |
| A message is sent or one actor cites their own effect | Require a linked authorized-action record and a distinct independent effect witness. |
| An effect arrives after the deadline on its due day | Keep the deadline miss. The daily view can still record the recovery. |
| A grade omits a case, relabels a replay, or alters the comparator | Refuse the input before publishing any scorecard. |
| A later correction hides an incorrect action | Keep earlier incorrect actions in the cumulative count. |
| An evaluator cannot assess a metric | Keep the eligible case-day in its denominator and report the bounds. |

Rewriting the frozen comparator would make deployment simpler. This adapter
keeps the original source and its fixture receipt intact. The only writes
are the caller's optional stdout redirect. The fixture test uses both arms
with independently labeled source catalogs and zero model calls.

## Run

```sh
python3 -B scorecard.py COMPARATOR.py PLAN.json BASELINE.json RELATE.json \
  BASELINE_WITNESSES.json RELATE_WITNESSES.json > DAILY_SCORECARD.json
```

Use a path whose comparator bytes match the plan's `comparator_sha256`.
Plan dates and case openings follow the paired comparator. Add
`daily_cutoffs` with one timezone-aware timestamp per day. Each case adds
`deadline`, `effect`, and `authorized_actors`. The deadline must be on
the due day at or before the shared checkpoint.

Each grade adds `cutoff`, `incorrect_action`, `rework`, `recurrence`,
and `review_minutes`. Use a boolean for each assessed harm and a
nonnegative integer for measured minutes. Use null when unknown. Record
`deadline_action` as `verified`, `missed`, or `unassessed` on the due
day. The semantic evaluator must establish complete deadline coverage
before assigning a miss. A late effect cannot change a recorded miss.

The evaluator's witness catalog carries `origin`, `arm`, `run_id`,
`corpus_sha256`, `native_receipt_sha256`, and `witnesses`. The grade
file pins the catalog bytes through `catalog_sha256` and carries the same
corpus and native receipt digests. The arms require separate native receipts.
A catalog entry carries `case_id`, `source`, `selector`, `version`,
`recorded_at`, and `kind`. Grade locators repeat the source, selector,
version, and timestamp. Typed positive harms require a matching witness.
Positive effort requires a matching `review_effort` witness with
`minutes`. Sum the distinct cited effort records for the case-day before
grading it.

For verified actions, cite both `authorized_action` and
`independent_effect` witnesses with the same `action_id` and `effect`.
Both identify an `actor`. The action actor must be eligible in the case
plan. The effect witness must be a different actor and must follow the
action. Log sends as `send` receipts. A send by itself does not qualify.

The adapter checks the admitted witness projection and records the input
digests. Source reconciliation, permissions, clock authority, and
semantic grading still require independent review. Fixture output tests
this contract and produces no experimental findings.

# Paired scorecard data contract

Run `python3 compare.py PLAN.json BASELINE.json RELATE.json`. The program
writes JSON to standard output. Use the comparison receipts with the original
grade files.

**Plan.** Supply `pair_id`, `input_sha256`, `dates`, and `cases`. The dates
are 20 ordered ISO business dates. A case has a stable `id`, business
`layer`, `opens_day`, and `due_day` from the common scenario. The input
fingerprint identifies the frozen setup, role grants, budgets, and events.
Separate review must establish the contents and authority of the manifest.

**Grade file.** Supply `origin` as `independent_simulation` or `fixture`,
`pair_id`, `plan_sha256` of the exact plan bytes, `input_sha256`, a unique
`run_id`, `arm` as `baseline` or `relate_pass`, and `grades`. A grade
has `case_id`, `day`, `certainty` as `resolved`, `open`, `conflicting`
or `unassessed`, `trace` as true, false, or null, `action` as `pending`,
`verified`, `incorrect`, or `unassessed`, and `evidence`.

An evidence locator has `source`, `selector`, and `recorded_at` as a
timezone-aware ISO timestamp. The evaluator checks it against the appropriate
arm's corpus. The utility enforces a recorded date at or before the scored
Santiago business day. Use an explicit grade for every eligible case-day.
Positive claims, contradictions, and incorrect actions need a witness.
An `open` grade can be supported by an explicit statement or a verified
search of the case evidence under the evaluator's coverage rules.

**Output.** Daily counts, uncertainty bounds, and paired differences share
the plan's denominator. No eligible cases produce no rate. The outcome at
the frozen deadline determines on-time credit. Later records stay visible
in daily grades without changing that deadline. The utility returns overall
and per-layer results. It does not verify the semantic fit of a citation
or establish causal effect from a single pair.

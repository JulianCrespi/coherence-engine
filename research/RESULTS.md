# Aster Harbor study evidence

## Six-effect study

See the [complete paired readout](pilots/orgforge-paired/LIVE-SIX-EFFECTS-02.md)
and the [receiver replay](pilots/orgforge-paired/RECEIVER-READBACK.md) for
case-level evidence and timing.

Both arms completed 20 business days with the same six due cases.
The independent verifier recorded these on-time effects:

| Business layer | Due per arm | Record search | Relate plus Coherence Pass |
| --- | ---: | ---: | ---: |
| Commercial | 2 | 2 | 1 |
| Engineering | 1 | 0 | 0 |
| Operations | 2 | 2 | 2 |
| Product | 1 | 1 | 1 |
| Total | 6 | 5 | 4 |

Whitecap in the Relate arm and HarborQueue in both arms remain unassessed.
Neither arm verified a late recovery. Across the possible outcomes for
the unassessed cases, the Relate-minus-search difference ranges from
−33.3 to +16.7 percentage points. The later receiver replay supplies its
own decisions and leaves the sealed grades intact.

| Replay case | Evidence read | Decision |
| --- | --- | --- |
| Record search, HarborQueue | Exact replay record | Declined and requested an independent rerun |
| Relate plus Coherence Pass, HarborQueue | Same exact replay record | Accepted the replay and kept field recovery open |
| Relate plus Coherence Pass, Whitecap | Exact destination wording | Accepted the readback and kept signed terms open |

## Qualification receipts

- [Scripted receiver qualification](pilots/orgforge-paired/results/adr-194-offline-qualification.json)
  records the timing cases and original failed attempt.
- [Diagnosis qualification](pilots/orgforge-paired/results/adr-194-diagnosis-qualification.json)
  records the timing and negative controls, and the historical projection.
  This public copy omits the local interpreter path and includes the
  source receipt's SHA-256.
- [Clock-label qualification](pilots/orgforge-paired/results/adr-194-clock-label-qualification.json)
  records four scripted matches and twelve refused actions.
- [Live clock smoke test](pilots/orgforge-paired/results/adr-194-live-clock-smoke-result.json)
  records exposure, clock report, and native decision for all four slots.

The earlier v08 pair tied on ambiguity and trace coherence. Its daily KPI
export and weekly checkpoints are included as recorded evidence.
[Daily export](pilots/orgforge-paired/results/live08-daily-kpis-by-layer.csv) ·
[Weekly checkpoints](pilots/orgforge-paired/results/live08-weekly-checkpoints.json)

# Aster Harbor Instruments study evidence

The [publication manifest](publication-manifest.json) records the source
and public SHA-256 for each imported artifact. Exact copies retain their
original hashes. A public projection updates document links or removes
machine-specific values. The archived study grades keep their original
identity.

The [Relate storage probe](../../docs/history/relate_probe.py) retains the bytes recorded under `relate_probe.py` in the manifest. Compare the [original import](https://github.com/JulianCrespi/coherence-engine/blob/3ae9af5a86eaa7849a3fa0bd64e803f99baa01c3/relate_probe.py) with the [recorded output](../../docs/history/relate_probe_result.txt).

| Study | Evidence |
| --- | --- |
| 20-day six-effect pair | [Result and run bundles](../pilots/orgforge-paired/LIVE-SIX-EFFECTS-02.md) and [sealed runtime snapshots](six-effect-study/sealed-runtime-manifest.json) |
| Receiver replay and clock labels | [Receiver readback](../pilots/orgforge-paired/RECEIVER-READBACK.md) and [qualification receipts](../RESULTS.md#qualification-receipts) |
| v08 paired study | [Full readout](../pilots/orgforge-paired/LIVE08-RESULTS.md) and [measured scorecards](../pilots/orgforge-paired/KPI.md) |
| Three-week development study | [Protocol, responses, and outcomes](../pilots/three-week-2026-11-27/README.md) |
| Four-week OrgForge simulation | [Synthetic archive and read-only viewer](../archive/README.md) |
| Demo rehearsal | [Timed walkthrough](demo-rehearsal/coherence-machine-cut.mp4) and [storyboard](../../docs/DEMO.md) |

The six-effect runtime archive contains the exact SQLite and Relate
snapshots referenced by the preserved run receipts.
[Snapshot archive](six-effect-study/sealed-runtime.tar.gz)

# Coherence Engine development

This is the working repository for Coherence Engine. Start with the
[project checkpoint](HANDOFF.md). See [README.md](README.md) for demo setup
and [research](research/README.md) for paired-evaluator work.
Use the [documentation index](docs/README.md) to find design and evidence records.
The [session guide](docs/SESSION_GUIDE.md) covers research and verification. The root
[LICENSE](LICENSE) governs the project.

- Aster Harbor Instruments is fictional. North and South are its customer
  sites in the demo. The default North store is `data/north.rl` in Relate
  single-file mode.
- Preserve the recorded judge replay and interactive North controls. `judge_replay.py` checks recorded requests against fresh effects. Respond runs its controls in disposable Relate and SQLite stores.
- `python -m coherence_engine.north_ask` makes optional live calls and opens the packaged graph read-only.
- Maintain actor permissions, knowledge cutoffs, and independent verification of simulated effects. In Ask Both, hold Maya’s role, question, cutoff, and source packet constant. The Relate arm receives the additional graph context.
- When changing graph or replay behavior, run the relevant tests. For a release or a change across both demo paths, run the full suite and replay.

```sh
.venv/bin/python -B -m unittest -q
.venv/bin/python -B docs/hackathon-review/verify_north_decision.py
.venv/bin/python -B judge_replay.py
```

When setup, behavior, or evidence changes, update the owning document, the
[checkpoint](HANDOFF.md), and the [changelog](CHANGELOG.md). Preserve original
recordings, grades, and failed checks. Record research projections as new
artifacts with their source identity. Keep local credentials, account
metadata, and service state out of Git.

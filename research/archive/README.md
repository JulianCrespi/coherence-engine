# Aster Harbor Instruments archive

This archive follows a separate four-week OrgForge simulation of Aster
Harbor Instruments. Fourteen fictional employees and their agents generate
records across ten simulated apps over 20 workdays. Use the archive to
inspect what work changed and follow its sources across teams. The local
viewer opens the published Relate graph, the day-by-day record, and the
audited business view.

## Run the viewer

For judge-facing Cypher exploration, [open the archive in Neo4j Browser on GitHub Pages](https://juliancrespi.github.io/coherence-engine/#relate). Use the research viewer below for its archive validation, historical cutoffs, and detailed source inspection.

From the repository root, install the viewer dependencies and extract the
bundled archive. The viewer binds to loopback and reads the extracted files.

```sh
.venv/bin/python -m pip install -r research/archive/requirements.txt
mkdir -p research/archive/data
tar -xzf research/archive/aster-harbor-archive.tar.gz -C research/archive/data
.venv/bin/python -B research/archive/viewer/serve.py
```

Open the [archive viewer](http://127.0.0.1:8768/). The **Knowledge graph**
tab links to the detail view. It supports person filtering, typed
relationships, cutoff controls, and stored Jina v3 passage vectors.
[Archived graph audit](AUDIT.md)

The [archive manifest](archive-manifest.json) pins the bundle and its
individual files. It carries both hashes when a public copy removes a
machine-specific path. The archived Relate graph and the startup graph are
exact copies. The [CEO reader](../pilots/aster-harbor-ceo/README.md) can use
the same archive files.

## Archive layout

| Location under `research/archive` | Contents |
| --- | --- |
| `data/aster-harbor-four-weeks` | Synthetic corpus, events, checkpoints, and archive verification |
| `data/aster-harbor-relate/nightly/state` | Current pointer and pinned graph generation |
| `data/aster-harbor-relate/aster-harbor-pbc.rl` | Employee-agent startup graph |
| `viewer/archive-policy.json` | Reviewed record-visibility policy for the pinned generation |

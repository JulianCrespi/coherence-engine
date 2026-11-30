# Aster Harbor CEO archive reader

Nerea's read-only agent searches shared business records and compares the
same question at two cutoffs. The reader reports the source range and a
bounded sample for each business area. Each cited passage includes its
witness ID, source selector, and digest.

In the recorded company-wide check, two fresh readers received the same
question at Day 1 and Day 20. Each used eight reads. Both briefs centered
on Tideglass, so coverage across distinct company workstreams remains
unverified. [Validation roadmap](../../VALIDATION_ROADMAP.md)

## Run with a verified archive

Set `ASTER_ARCHIVE_STATE` to the archive state directory, `ASTER_ARCHIVE_POLICY`
to the matching reviewed policy, and `ASTER_ARCHIVE_STARTUP` to the startup
graph. Use an interpreter with the `mcp` package for the stdio server and an
interpreter with Relate 1.2.0 for native reads. The checkout includes the
reader, bundled archive, and reviewed policy digest. Extract the archive
using the [archive setup](../../archive/README.md). From this directory,
use the following paths unless you extracted it elsewhere.

```sh
export ASTER_ARCHIVE_STATE=../../archive/data/aster-harbor-relate/nightly/state
export ASTER_ARCHIVE_POLICY=../../archive/viewer/archive-policy.json
export ASTER_ARCHIVE_STARTUP=../../archive/data/aster-harbor-relate/aster-harbor-pbc.rl
```

From this directory, run the stdio server with the synthetic CEO identity.

```sh
python -B mcp_server.py \
  --relate-python ../../../.venv/bin/python \
  --state "$ASTER_ARCHIVE_STATE" \
  --policy "$ASTER_ARCHIVE_POLICY" \
  --startup "$ASTER_ARCHIVE_STARTUP" \
  --agent agent:aster-harbor:nerea
```

Use `ceo_overview` for a topic-free scan, `ceo_search` for one cutoff, and
`ceo_compare` for two cutoffs. The tool admits shared records within the
CEO assignment and cutoff.

Run the same command with `verify_ceo.py` in place of `mcp_server.py` and
omit `--agent` to verify the archive connection. Run
`python -B -m unittest -q test_trial_read` for local receipt and shared
budget checks. Both checks run without a model session.

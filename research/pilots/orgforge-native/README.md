# Native OrgForge verification

Run the five-day Apex Athletics scenario with the signed-in GPT-6.2 Sol Low model. The runner pins both planner and writer. It records every completion and refuses to reuse a populated simulator database.

## Prepare the isolated run

Use OrgForge revision `1da5e4b51e22f4a82db4b003becc9cb42cfec34b`, its Python environment, and MongoDB Atlas Local on loopback port 27029. Copy the source and configuration into a fresh directory. Use the archived Apex `run-config.yaml` as the copy's `config/config.yaml`. Keep authentication with the signed-in Codex client.

Apply [the compatibility patch](orgforge.patch) to the copy. It retains the reduced seed roster of two vendor and two customer contacts. It repairs design event logging, Jira persistence, concurrent Slack exports, and unresolved-incident interpolation.

```sh
git -C "$source_copy" apply --check "$pilot_dir/orgforge.patch"
git -C "$source_copy" apply "$pilot_dir/orgforge.patch"
python -B "$pilot_dir/sol_week.py" --source "$source_copy" \
  --out "$working_dir/week" --database "$fresh_database" > "$working_dir/generation.log" 2>&1
```

Use `$working_dir/source` as `$source_copy`. The runner redirects OrgForge's default export location to the configured export. Use a separate fresh source copy and database if you run the optional `--probe` first.

## Reproduce the paired study source

Check out the audited upstream revision and apply
[the paired source patch](paired-source.patch) to a fresh copy. This patch
includes the original compatibility changes. The paired study pins the
22 Python source files in its [manifest](../orgforge-four-weeks/manifest.json).
Use the [paired study scenario](../orgforge-four-weeks/scenario.yaml) for
the study configuration. Keep the upstream [MIT license](LICENSE-ORGFORGE)
with the patched copy.

## Verify before admitting records

```sh
python -B "$pilot_dir/verify_upstream.py" "$source_copy"
python -B "$pilot_dir/collect_week.py" --work "$working_dir" \
  --out "$archive_dir" --baseline "$preceding_sol_archive"
```

The collector checks five database checkpoints, matching Jira IDs, every design event's linked work, exact Slack message parity, and telemetry provenance. It rejects completion receipts with model failures or logged exceptions. It preserves the accepted export and hashes in a new archive. Use the preceding Sol archive for a same-scenario comparison.

Apply the role's timestamp cutoff to individual messages before graph admission. Keep the simulator day label for provenance. [Evidence helpers](evidence.py)

Datadog rows identify their post-run interpolation. The series keeps an unresolved incident's synthetic nadir until the simulator records a resolution. Treat wearable recovery as a separate outcome that needs its own receipt.

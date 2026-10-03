# Pre-event calibration (run ALL DAY tomorrow on the Mac mini)

Use the **exact** production hardware, OS, Python, harness, and test set you
will use during the event. Do not invent a `Bref` or a stability threshold —
this script only writes measurements.

## Command to run tomorrow

From the `ZipIt` directory, on the dedicated Mac mini:

```bash
# stay awake; 8 hours (edit --hours if you have more / less time)
caffeinate -i -d python3 cli.py calibrate --suite suite_8_8 --hours 8

# equivalent:
caffeinate -i -d python3 ranking/pre_event/calibrate.py --set suite_8_8 --hours 8
```

Optional flags:

```bash
python3 cli.py calibrate --suite suite_8_8 --hours 8 --cycle-sleep 30
python3 cli.py calibrate --suite suite_8_8 --minutes 20          # smoke test only
# only if you have decided to study sudo purge (not the default):
python3 cli.py calibrate --suite suite_8_8 --hours 8 --purge
```

Before starting:

1. Plug in power. Turn **off** Low Power Mode.
2. Quit browsers, sync clients, updates.
3. Same checkout, same suite (e.g. `suite_8_8`, or the live one), same Python 3.10+.
4. Leave the machine alone for the duration.

## Files to send back

After it finishes (or if you stop it, send whatever is already written):

```
ranking/pre_event/output/
  idle_noise.csv
  baseline_repeats.csv
  thermal_drift.csv
  cache_cold_warm.csv
  cycles.jsonl
  suggested_protocol.json    # computed from YOUR measurements only
  summary.txt
```

Paste `suggested_protocol.json` fields into
`ranking/during_event/config.json` (`bref_seconds`, `stability_threshold`,
`repeats` if the data says 3 is not enough). Do not hand-wave replacements.

## What it measures

- **Idle noise**: spawn a no-op worker-sized process, record wall time.
- **Baseline repeats**: `snake_feedback` on the probe boards, several times
  per cycle, all day — distribution, CV, outliers.
- **Cold vs warm**: first run in a cycle vs immediately subsequent runs
  (page cache + CPU warm-up). Optional `purge` if you pass `--purge`.
- **Thermal / clock drift**: timestamp + runtime CSV you can plot.

The script never fills `during_event/config.json` by itself. You review the
CSVs and paste.

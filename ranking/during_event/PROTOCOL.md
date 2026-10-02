# During-event ranking robot (Mac mini)

Provisional leaderboard. Final rankings come from `ranking/post_event/`.

This folder implements the protocol in [timing.txt](timing.txt) (copied from the
repo root). **Calibration numbers are placeholders.** Do not invent `Bref` or
the B1/B2 stability threshold. After tomorrow's all-day run, paste values from
`ranking/pre_event/output/suggested_protocol.json` into `config.json`.

## Machine notes (Mac mini, keep fixed after calibration)

- Dedicated box: no extra workloads, no software updates mid-event.
- Keep the machine awake: the robot wraps children in `caffeinate -i -d` on Darwin.
- Set `NSAppSleepDisabled=YES` in the worker environment (App Nap still cannot be
  fully killed from userspace for every process).
- Apple Silicon: no portable userspace CPU-cache flush; no reliable core
  affinity. Treat cache as an experimental condition (warm by default).
- Optional cold-page-cache: `sudo purge` — only if pre-event data shows a large
  first-run filesystem effect. The robot does **not** call `purge` unless you
  add it after seeing calibration CSVs.
- Prefer plugging in power; disable Low Power Mode.

## Measurement (each submission)

```
cache condition → probe B1 → S1,S2,S3 (condition between if configured) → probe B2
```

- `S = median(S1,S2,S3)` where each Si is **sum of per-board wall times** for
  the suite (unsolved boards still contribute their timed attempt).
- Probe = `snake_feedback` on `probe_boards` (same load path as contestants).
- `Blocal = median` of the probe samples surrounding the submission.
- If `Bref` is set: `normalized = S * Bref / Blocal`.
- Instability: `|B2-B1| / mean(B1,B2) > stability_threshold` → rerun once, else
  mark `unstable` and keep raw data. Threshold stays `null` until you paste it.

## Command

```bash
# from zip-competition/
python3 cli.py rank --set set_01 --mode in-event
# equivalent:
python3 ranking/during_event/rank.py --set set_01
```

Writes `ranking/during_event/output/leaderboard_<set>.json` plus raw rows.
The UI / README must call these **provisional**.

Until calibration is pasted, ranking is by solved count, then raw median suite
time (unnormalized), with `normalization_applied: false`.

# Post-event final evaluation

Freeze submissions, Python, and the test set at the deadline. Then:

```bash
python3 cli.py rank --suite suite_8_8 --mode post-event
# or a larger hidden set when you have one:
python3 cli.py rank --suite suite_8_8 --mode post-event
```

Interleaving (from `config.json`):

- Shuffle boards and submissions with a recorded seed.
- Round-robin: for each board, run every submission (one isolated process each).
- Second pass reverses board order to cancel order bias.
- Probe `snake_feedback` every K blocks; condition the suite JSON between cells.
- Bootstrap 95% CI on per-submission median board times.
- If `ranking/during_event/config.json` has a real `Bref`, apply the same
  `S * Bref / Blocal` idea using interleaved probe measurements as `Blocal`.

Writes `ranking/post_event/output/final_<set>.json`.

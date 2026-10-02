# Schedule manager (final competition day)

**Placeholder.** This package will own the live event orchestration: what to run,
when, and where outputs land. Everything participant-specific already lives under
`submissions/submission_NN/`; the schedule manager should only *invoke* the
existing tools, not duplicate scoring or storage.

## Planned responsibilities (not implemented yet)

| Phase | Who runs it | Writes to |
| --- | --- | --- |
| Pre-event calibration | Mac mini, all day before | `ranking/pre_event/output/` |
| During-event probes + runs | Schedule manager | `ranking/during_event/output/` |
| Post-event interleaved rank | Schedule manager | `ranking/post_event/output/` |
| Per-team eval / replays | `cli.py run` / `cli.py record` | `submissions/<id>/results.csv`, `submissions/<id>/logs/` |
| Aggregate leaderboard | `cli.py summarize` | `ranking/output/SUMMARY.md` |

## Handoff from the rest of the repo

- **Test boards:** `testcases/set_NN/` (`boards.json`, `baselines.json`, `meta.json`).
- **Search engine:** `zipcomp/engine.py` (best-score search, dedup, metrics).
- **Ranking robots:** `ranking/pre_event/`, `ranking/during_event/`, `ranking/post_event/`.
- **Visualisation:** `cli.py visualise` → reads submissions + replays from `submissions/*/logs/` only.
- **Config:** `ranking/during_event/config.json` (paste `bref_seconds` after calibration).

## Future contents here

- `schedule.yaml` — heat order, submission IDs, set name, repeat counts.
- `run_block.py` — execute one scheduled block (condition → measure → store).
- Event log under `schedule_manager/logs/` (operational only, not participant scores).

Until then, run blocks manually via `cli.py` as documented in the root README.

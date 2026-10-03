# Future tasks

## Event-day orchestration (was `schedule_manager/`, never implemented)

A scheduler that only *invokes* existing tools, not duplicating scoring or storage:

- `schedule.yaml`: heat order, submission IDs, suites, repeat counts.
- `run_block.py`: execute one block (condition, measure, store) via `ranking/`.
- Weighted multi-suite final: `ranking/` ranks one suite at a time; combine
  per-suite results with the weights in `testcases/suites.json`, as `arena/` does.

## Hardening submissions

- Sandboxed run: memory cap and an import hook, on top of the static checks
  (`zipcomp/contract.py`).
- Per-call time guard on `cost` (one slow state can stall a run).
- Record Python version and `config/engine.json` hash in arena / ranking outputs.

## Ranking

- Backtrack-first ranking option: rank by `backtrack_cells` among submissions
  that solve everything, using time only as the tie-break. It doesn't depend on hardware.
- Decide when to switch `prune` / `tiebreak` on in `config/engine.json`.

## Engine ideas

- Beam width cap, or an expansion budget per number segment.
- Optional "remaining cells" admissible bound for A*-style variants.

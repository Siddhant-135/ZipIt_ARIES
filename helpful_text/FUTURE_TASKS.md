# Future tasks

## Event-day orchestration (was `schedule_manager/`, never implemented)

A scheduler that only *invokes* existing tools, not duplicating scoring or storage:

- `schedule.yaml`: heat order, submission IDs, suites, repeat counts.
- `run_block.py`: execute one block (condition, measure, store) via `ranking/`.
- Run `cli.py leaderboard` as the official ranking on the Mac mini; decide
  `timing.repeats` from a `--noise` run there.

## Hardening submissions

- Sandboxed run: memory cap and an import hook, on top of the static checks
  (`zipcomp/contract.py`).
- Per-call time guard on `cost` (one slow state can stall a run).
- Record Python version and `config/engine.json` hash in arena / ranking outputs.

## Ranking

- Open level 4 when someone nears it ("Next level" column); design levels
  beyond 6 if the locked ceilings fall (bigger boards, tighter caps).
- Optional per-level cap on microseconds per expansion (anti hidden search;
  machine-dependent, so generous).
- Decide when to switch `prune` / `tiebreak` on in `config/engine.json`.

## Engine ideas

- Beam width cap, or an expansion budget per number segment.
- Optional "remaining cells" admissible bound for A*-style variants.

# Zip AI Search Competition

Teams write a **cost function** that guides a best-first search through the
Zip puzzle: draw one path through every cell of an N x N grid, visiting the
numbers 1..K in order, never crossing a wall. The engine does the searching;
a submission only decides which partial path looks most promising.

## Setup

- Python 3.10+ (standard library only, nothing to `pip install`).
- macOS or Linux. Run every command from the repository root.

```bash
python3 --version                 # 3.10 or newer
python3 cli.py list               # suites and submissions found
python3 cli.py check --game       # contracts + game/engine self-test (a few seconds)
python3 cli.py leaderboard        # official ranking: levels cleared, then time ratio (~15 min for all 16 samples)
python3 cli.py arena              # every submission on every suite, per-suite tables (add --workers 9: ~20 min)
python3 cli.py visualise          # http://localhost:8000, watch replays
```

The test suites are already in `testcases/`. To rebuild them from
`testcases/suites.json`: `python3 cli.py generate`.

## Writing a submission

Copy `submissions/submission_01/` to a new number and edit `search.py`:

```python
from helpers import CostFunction, bfs_to_next, is_hopeless

class Cost(CostFunction):
    name = "my_team"

    def cost(self, state):                 # lower = explored first
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):
            return n ** 4
        return state.numbers_left * n * n + state.cells_left * n + bfs_to_next(state)
```

Then `python3 cli.py check` and `python3 cli.py leaderboard --submissions submission_NN`.
Full guide: [helpful_text/SUBMISSION_GUIDE.md](helpful_text/SUBMISSION_GUIDE.md).

## How ranking works

1. **Levels** (`config/levels.json`): each level is a set of suites with a
   maximum number of **expansions** per board. Solved means solved within
   that cap, which is deterministic and the same on every machine. Three
   levels are open at launch; levels 4-6 are locked ceilings to open later.
2. **Within a level**: time ratio against a reference solver timed in the
   same session (lower is better).

Details: [helpful_text/LEVELS.md](helpful_text/LEVELS.md).

## Layout

| Path | What |
| --- | --- |
| `cli.py` | the one entry point (`python3 cli.py -h`) |
| `submissions/submission_NN/` | `search.py` + `logs/` replays. 01-16 are samples, roughly simplest first |
| `helpers/` | `CostFunction` base class + measurement helpers submissions may import |
| `testcases/suites.json`, `testcases/suite_N_K/` | suite list with weights; generated boards (N x N, K numbers) |
| `arena/` | leaderboard (levels), per-suite arena, stability study; results in `arena/output/` |
| `zipcomp/` | game rules, state view, engine, contract validator, generator, baselines, replays |
| `config/engine.json` | default budgets (`max_expansions`; `time_limit` = 120 s safety timeout) and the `prune` / `tiebreak` switches (off) |
| `config/levels.json` | levels: suites, expansion caps, timing settings |
| `visualiser/` | local replay viewer |
| `ranking/` | Mac mini timing robots (see below) |
| `helpful_text/` | all guides |
| `examples/` | the original Zip web game used as reference + screenshots |

## Guides (`helpful_text/`)

| File | For |
| --- | --- |
| [SUBMISSION_GUIDE.md](helpful_text/SUBMISSION_GUIDE.md) | contract, design rules, the 16 samples, rejection rules |
| [LEVELS.md](helpful_text/LEVELS.md) | levels, leaderboard, time ratio and its noise, gaming risk |
| [HELPERS.md](helpful_text/HELPERS.md) | every `state` field and helper |
| [GAME_AND_ENGINE.md](helpful_text/GAME_AND_ENGINE.md) | rules, search order, completeness, metrics |
| [SUITES.md](helpful_text/SUITES.md) | suite naming, weights, generator, adding a suite |
| [ARENA.md](helpful_text/ARENA.md) | local arena, CSV columns, ranking formula, `--stability` study |
| [EVALUATION.md](helpful_text/EVALUATION.md) | difficulty per suite, which ideas reliably beat which, level stability |
| [VISUALISER.md](helpful_text/VISUALISER.md) | replays and the viewer |
| [FUTURE_TASKS.md](helpful_text/FUTURE_TASKS.md) | open work |

## For the Mac mini person (official timing)

Levels are decided by expansions, so they need no special hardware. Only the
within-level time ratio does. The simplest official run is the leaderboard
itself on the quiet Mac mini (see "How stable is it?" in
`helpful_text/LEVELS.md`: raise `timing.repeats` in `config/levels.json` to
5-7 and check `--noise 3` first):

```bash
caffeinate -i python3 cli.py leaderboard
python3 cli.py leaderboard --noise 3 --submissions submission_05,submission_15
```

The older per-suite timing robots in `ranking/` still work on any one suite.
They haven't been re-validated since the suite/arena rework, so smoke-test
them first.

1. **Prepare the machine:** plugged in, Low Power Mode off, browsers/sync/updates
   closed, same Python 3.10+ as you'll use live. Fresh checkout of this repo.
2. **Sanity check:**
   ```bash
   python3 cli.py check --game
   python3 cli.py arena --suites suite_6_8 --no-replays       # ~1 min, proves the engine runs
   ```
3. **Smoke-test the robots (20 minutes):**
   ```bash
   python3 cli.py calibrate --suite suite_8_8 --minutes 20
   python3 cli.py rank --suite suite_6_8 --mode in-event
   ```
4. **Calibrate all day before the event** (writes `ranking/pre_event/output/`):
   ```bash
   caffeinate -i -d python3 cli.py calibrate --suite suite_8_8 --hours 8
   ```
   Then paste `bref_seconds` and `stability_threshold` from that output into
   `ranking/during_event/config.json`. Don't invent them. Details:
   `ranking/pre_event/README.md`, `ranking/during_event/PROTOCOL.md`.
5. **During / after the event**, per suite:
   ```bash
   python3 cli.py rank --suite suite_8_8 --mode in-event
   python3 cli.py rank --suite suite_8_8 --mode post-event
   ```
   Outputs go to `ranking/during_event/output/` and `ranking/post_event/output/`.
6. **Still to build:** the event-day scheduler (`helpful_text/FUTURE_TASKS.md`).
   Overall ranking now comes from `cli.py leaderboard`.

Inside `ranking/` the scripts still call their argument `--set`; it takes a
suite name (`--set suite_8_8`). The probe boards in the `ranking/*/config.json`
files are `board_01`/`board_02`, which exist in every suite.

## License

The board generator is adapted from zip-puzzle-game (MIT). See `THIRD_PARTY_NOTICES.md`.

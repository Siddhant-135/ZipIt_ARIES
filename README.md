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
python3 cli.py arena              # run every submission on every suite (~5 min)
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

Then `python3 cli.py check` and `python3 cli.py arena`. Full guide:
[helpful_text/SUBMISSION_GUIDE.md](helpful_text/SUBMISSION_GUIDE.md).

## Layout

| Path | What |
| --- | --- |
| `cli.py` | the one entry point (`python3 cli.py -h`) |
| `submissions/submission_NN/` | `search.py` + `logs/` replays. 01-05 are the sample ladder, simplest first |
| `helpers/` | `CostFunction` base class + measurement helpers submissions may import |
| `testcases/suites.json`, `testcases/suite_N_K/` | suite list with weights; generated boards (N x N, K numbers) |
| `arena/` | local head-to-head runner; results in `arena/output/` |
| `zipcomp/` | game rules, state view, engine, contract validator, generator, baselines, replays |
| `config/engine.json` | budgets (`max_expansions`, `time_limit`) and the `prune` / `tiebreak` switches (off) |
| `visualiser/` | local replay viewer |
| `ranking/` | Mac mini timing robots (see below) |
| `helpful_text/` | all guides |
| `examples/` | the original Zip web game used as reference + screenshots |

## Guides (`helpful_text/`)

| File | For |
| --- | --- |
| [SUBMISSION_GUIDE.md](helpful_text/SUBMISSION_GUIDE.md) | contract, design rules, sample ladder, rejection rules |
| [HELPERS.md](helpful_text/HELPERS.md) | every `state` field and helper |
| [GAME_AND_ENGINE.md](helpful_text/GAME_AND_ENGINE.md) | rules, search order, completeness, metrics |
| [SUITES.md](helpful_text/SUITES.md) | suite naming, weights, generator, adding a level |
| [ARENA.md](helpful_text/ARENA.md) | local arena, CSV columns, ranking formula, `--stability` study |
| [EVALUATION.md](helpful_text/EVALUATION.md) | is the difficulty right, and does each sample reliably beat the last? |
| [VISUALISER.md](helpful_text/VISUALISER.md) | replays and the viewer |
| [FUTURE_TASKS.md](helpful_text/FUTURE_TASKS.md) | open work |

## For the Mac mini person (official timing)

The arena is for development on any laptop. Official, hardware-controlled
timing runs on one dedicated Mac mini using `ranking/`, which ranks **one suite
at a time**. It has not been re-validated since the suite/arena rework, so
please smoke-test it first.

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
6. **Still to build:** combining the per-suite results into one final ranking with
   the weights in `testcases/suites.json` (the arena's `rankings.md` shows the
   intended formula), and the event-day scheduler (`helpful_text/FUTURE_TASKS.md`).

Inside `ranking/` the scripts still call their argument `--set`; it takes a
suite name (`--set suite_8_8`). The probe boards in the `ranking/*/config.json`
files are `board_01`/`board_02`, which exist in every suite.

## License

The board generator is adapted from zip-puzzle-game (MIT). See `THIRD_PARTY_NOTICES.md`.

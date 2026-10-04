# Levels and the leaderboard

```bash
python3 cli.py leaderboard                                  # all 16 samples: ~15 min on a laptop
python3 cli.py leaderboard --submissions submission_15      # just yours
python3 cli.py leaderboard --no-timing                      # levels only (~3 min)
python3 cli.py leaderboard --noise 5 --submissions submission_05   # how stable is the time ratio?
```

Output in `arena/output/`: `leaderboard.md` and `leaderboard.csv` (one row per
submission), `level_boards.csv` (every board a submission was tested on),
`noise.md` (for `--noise`).

## How you are ranked

1. **Highest level cleared** (more is better). Decided by **expansions only**,
   so it is identical on every machine: 9.9 s vs 10.1 s can never change it.
2. **Within a level: time ratio** on that level's boards (lower is better).

## Clearing a level

Each level in `config/levels.json` is a list of requirements:

```json
{"suite": "suite_9_6", "max_expansions": 20000, "min_solved": 5}
```

A board counts as solved only if the search finishes within
`max_expansions`. A requirement is met when at least `min_solved` of the
suite's boards are solved (default: all of them). A level is cleared when
all its requirements are met and every lower level is cleared too.

The wall clock is only a safety net (`safety_timeout_s`, 120 s per board). A
run that hits it is reported as `time_limit`. That should only happen if
something hangs, because the expansion caps are far smaller.

### Launch levels

| Level | Name | Requirements (max expansions per board) | What it takes | Cleared by (samples) |
| ---: | --- | --- | --- | --- |
| 1 | Walker | suite_6_8: 50k, suite_6_4: 150k | real walking distance (BFS) | 02, 03, 04 and everything above |
| 2 | Guard | suite_7_10, suite_7_6, suite_8_12: 30k each | a dead-state check | 05-10, 13 and everything above |
| 3 | Navigator | suite_8_8: 45k, suite_9_9: 30k, suite_9_6: 5 of 10 within 20k | dead-state checks plus a good move order | 11, 12, 14, 15, 16 |

Why these numbers, from the sample data (`helpful_text/EVALUATION.md`):
- Level 1: BFS needs at most 31k and 136k on those suites; the Manhattan
  starter needs 63k and fails one 6_4 board.
- Level 2: nothing without a dead-state check solves suite_7_6 at all (even
  at 200k); every entry with one needs at most 3.4k here and at most 23k on
  fresh boards, hence 30k.
- Level 3: plain dead-state entries need 50k-200k on 9_9; the Warnsdorff
  family needs 9k-25k. The 9_6 part leaves room for one or two unlucky
  boards.

### Locked levels (future)

| Level | Name | Requirements | Why it's locked |
| ---: | --- | --- | --- |
| 4 | Pathfinder | 9_6 all within 100k; 10_12, 10_8, 10_6: 9 of 10 each within 100k | best sample (16, kitchen sink) gets 9_6 10/10 but only 7-8/10 on 10_12 and 10_8 |
| 5 | Oracle | every 10x10 board within 20k | expected to need things beyond a cost function (pruning, tie-breaking, learned guidance, a different search) |
| 6 | Perfect | every board of every suite within 4 x cells | almost no wrong turns anywhere: a ceiling, kept out of reach |

Locked levels are evaluated (for submissions that reach them) and shown as
progress, but they don't count for rank until opened.

### Adding or opening a level

1. When submissions get close to a locked level (watch the "Next level"
   column), flip its `status` to `open`, maybe after loosening a cap.
2. To add a new top level: add suites if needed (`testcases/suites.json`,
   then `cli.py generate --suites ...`), measure with
   `cli.py arena --stability --submissions <best ones>` and
   `cli.py leaderboard --no-timing`, then set caps a little above what the
   best entries need (ceilings: just beyond the best).
3. Never change an open level's requirements mid-event. Add a new level
   instead, so earlier clears stay valid.

## The time ratio

For each board of the scored level (the highest open level you cleared):

- your search runs with that level's cap, and the **baseline**
  (`snake_feedback`, a Warnsdorff-ordered DFS with connectivity pruning,
  capped at 20k expansions = a fixed amount of reference work) runs on the
  same board;
- each is timed `repeats` times (default 3) after `warmup` untimed runs,
  alternating which goes first, with Python's garbage collector off;
- board ratio = median(your time) / median(baseline time). A board you don't
  solve within the cap counts double (PAR-2).

Your ratio is the geometric mean of the board ratios. **Lower is better**:
0.50 means about twice as fast as the reference work on those boards. Ratios
only compare entries on the same level (different levels use different
boards).

### How stable is it?

Measured on a MacBook (11 cores, normal background load), 5 full timing
passes each (`--noise 5`):

| Submission | Level | Ratio range over 5 passes | Std | Max - min |
| --- | ---: | --- | ---: | ---: |
| 02 BFS walker | 1 | 30.37 - 30.60 | 0.3% | 0.8% |
| 05 safe walker | 2 | 1.3617 - 1.3691 | 0.2% | 0.5% |
| 15 full-gate Warnsdorff | 3 | 0.2865 - 0.2881 | 0.2% | 0.5% |

Across two separate full leaderboard runs (different sessions, same
laptop), every ratio agreed within 1.6% (12: 0.124 / 0.126, 14: 0.205 /
0.205, 15: 0.281 / 0.283, 05: 1.365 / 1.363). The only rank that changed was
05 vs 08 (1.365 / 1.368, then 1.363 / 1.360): a 0.2-0.6% gap, inside the noise.

So the second significant digit is solid and the third moves by a few units.
Two entries whose ratios differ by less than about 1% should be treated as
tied on this laptop. Because the ratio divides by a baseline timed in the
same session, a uniformly faster or slower machine cancels out. What remains
is run-to-run jitter.

To get third-decimal stability on the Mac mini:
- Quiet machine: nothing else running, `caffeinate -i`, plugged in, same
  thermal state (do a warm-up pass first).
- More repeats: noise falls roughly with the square root of the number of
  runs, so going from 0.5% to 0.05% spread needs about 100x the runs. More
  practical: `repeats` 5-7 and repeat the whole pass 3 times, taking the
  median of passes (`--noise 3` prints all three).
- Keep interleaving on (it cancels slow drifts such as thermal throttling)
  and the garbage collector off (already the default).
- If ratios still tie, report them as tied rather than splitting by noise.

## Gaming risk: cheap expansions

Expansions decide levels, so a `cost()` that secretly runs its own search
(walking `state.neighbours` many moves ahead) could reach a level with few
expansions while doing a lot of hidden work. Mitigations:

- **Time is still the within-level rank**, so hidden work shows up there.
- **Microseconds per expansion** is printed for everyone (the samples range
  from 3 to about 220). Above `review_us_per_expansion` (2000) the
  leaderboard marks the entry "review": look at its `cost()` before
  accepting the level.
- The 120 s safety timeout stops anything extreme.
- The contract already forbids touching the engine's internals (anything
  starting with `_`), imports outside the allowed list, and file / network
  access.

If this becomes a real problem, a stricter option is to cap the microseconds
per expansion as part of a level requirement (machine-dependent, so set it
generously).

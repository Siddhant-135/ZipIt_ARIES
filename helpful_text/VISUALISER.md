# Visualiser and replays

```bash
python3 cli.py visualise            # http://localhost:8000
python3 cli.py visualise --port 8001
```

Pick a suite, a submission and a replay, then Stream. The visualiser only
reads `submissions/*/logs/*.jsonl`; it never runs anything unless you press
Record in the UI.

## Two kinds of replay

| File | Made by | Shows |
| --- | --- | --- |
| `<id>__<suite>__<board>__path.jsonl` | `cli.py arena` (every board) | the final path, drawn cell by cell |
| `<id>__<suite>__<board>.jsonl` | `cli.py record <id> <board> --suite <suite>` | every expansion: watch the search branch and backtrack |

Full replays can be large (one line per expansion; tens of MB for a weak
submission on 8x8). Record them for the boards you're curious about.

```bash
python3 cli.py record submission_05 board_06 --suite suite_8_8
python3 cli.py record submission_05 board_06 --suite suite_8_8 --path-only
```

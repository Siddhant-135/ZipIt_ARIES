"""Zip AI Search CLI.

  python3 cli.py generate
  python3 cli.py run submission_01 --set set_01
  python3 cli.py rank --set set_01 --mode in-event
  python3 cli.py rank --set set_01 --mode post-event
  python3 cli.py record submission_01 board_01 --set set_01
  python3 cli.py visualise
  python3 cli.py calibrate --set set_01 --hours 8
  python3 cli.py summarize --set set_01
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def cmd_generate(args):
    from zipcomp.factory import generate_set
    from zipcomp.paths import next_set_name
    name = args.name or next_set_name()
    generate_set(args.config, out_name=name, time_baselines=not args.skip_baselines)


def cmd_run(args):
    from zipcomp.eval import evaluate_submission, print_eval_table
    boards = args.boards.split(",") if args.boards else None
    result = evaluate_submission(
        args.submission,
        args.set,
        runs=args.runs,
        max_expansions=args.max_expansions,
        time_limit=args.time_limit,
        boards_filter=boards,
        fresh_baselines=args.fresh_baselines,
    )
    print_eval_table(result)


def cmd_rank(args):
    if args.mode in ("in-event", "during", "during-event"):
        from ranking.during_event.rank import main as rank_main
        sys.argv = ["rank.py", "--set", args.set] + (["--only", args.only] if args.only else [])
        rank_main()
    elif args.mode in ("post-event", "post"):
        from ranking.post_event.rank import main as rank_main
        sys.argv = ["rank.py", "--set", args.set] + (["--only", args.only] if args.only else [])
        rank_main()
    else:
        raise SystemExit("mode must be in-event or post-event")


def cmd_record(args):
    from zipcomp.record import record_match
    info = record_match(args.submission, args.board, args.set,
                        max_expansions=args.max_expansions, time_limit=args.time_limit)
    print(f"{args.submission} vs {args.board} ({args.set}): {info['status']}, "
          f"{info['expansions']} expansions -> {info['path']}")


def cmd_visualise(args):
    from visualiser.server import main as vis_main
    os.environ["PORT"] = str(args.port)
    vis_main()


def cmd_calibrate(args):
    from ranking.pre_event.calibrate import main as cal_main
    argv = ["calibrate.py", "--set", args.set]
    if args.hours is not None:
        argv += ["--hours", str(args.hours)]
    if args.minutes is not None:
        argv += ["--minutes", str(args.minutes)]
    if args.cycle_sleep is not None:
        argv += ["--cycle-sleep", str(args.cycle_sleep)]
    if args.purge:
        argv += ["--purge"]
    sys.argv = argv
    cal_main()


def cmd_summarize(args):
    from ranking.summarize import build_summary, write_summary
    payload = build_summary(args.set)
    json_path, md_path = write_summary(payload)
    print(f"wrote {md_path}\nwrote {json_path}")


def cmd_list(_args):
    from zipcomp.paths import list_sets, list_submissions
    print("sets:", ", ".join(list_sets()) or "(none)")
    print("submissions:", ", ".join(list_submissions()) or "(none)")


def main():
    ap = argparse.ArgumentParser(description="Zip AI Search competition")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="create the next testcases/set_NN")
    g.add_argument("--config", default=os.path.join(ROOT, "testcases", "config.json"))
    g.add_argument("--name")
    g.add_argument("--skip-baselines", action="store_true")
    g.set_defaults(func=cmd_generate)

    r = sub.add_parser("run", help="evaluate a submission folder on a set")
    r.add_argument("submission")
    r.add_argument("--set", default="set_01")
    r.add_argument("--runs", type=int, default=5)
    r.add_argument("--max-expansions", type=int, default=200_000)
    r.add_argument("--time-limit", type=float, default=20.0)
    r.add_argument("--boards", help="comma-separated board ids")
    r.add_argument("--fresh-baselines", action="store_true")
    r.set_defaults(func=cmd_run)

    k = sub.add_parser("rank", help="build a leaderboard")
    k.add_argument("--set", default="set_01")
    k.add_argument("--mode", default="in-event", help="in-event | post-event")
    k.add_argument("--only", help="comma-separated submission_NN")
    k.set_defaults(func=cmd_rank)

    rec = sub.add_parser("record", help="write a replay JSONL into the submission logs/")
    rec.add_argument("submission")
    rec.add_argument("board")
    rec.add_argument("--set", default="set_01")
    rec.add_argument("--max-expansions", type=int, default=200_000)
    rec.add_argument("--time-limit", type=float, default=20.0)
    rec.set_defaults(func=cmd_record)

    v = sub.add_parser("visualise", help="local replay server")
    v.add_argument("--port", type=int, default=8000)
    v.set_defaults(func=cmd_visualise)

    c = sub.add_parser("calibrate", help="Mac mini all-day pre-event calibration")
    c.add_argument("--set", default="set_01")
    c.add_argument("--hours", type=float)
    c.add_argument("--minutes", type=float)
    c.add_argument("--cycle-sleep", type=float)
    c.add_argument("--purge", action="store_true")
    c.set_defaults(func=cmd_calibrate)

    s = sub.add_parser("summarize", help="aggregate submission results.csv → ranking/output/SUMMARY.md")
    s.add_argument("--set", help="filter to one test set (e.g. set_01)")
    s.set_defaults(func=cmd_summarize)

    ls = sub.add_parser("list", help="show sets and submissions")
    ls.set_defaults(func=cmd_list)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

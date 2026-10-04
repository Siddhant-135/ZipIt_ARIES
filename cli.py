"""Zip AI Search CLI.

Everyday:
  python3 cli.py generate                         # (re)build every testcases/suite_N_K from testcases/suites.json
  python3 cli.py check                            # contract check for every submission
  python3 cli.py check --game                     # + rules / engine completeness / validator self-test
  python3 cli.py leaderboard                      # levels cleared + time ratio -> arena/output/leaderboard.md
  python3 cli.py arena                            # every submission x every suite -> arena/output/
  python3 cli.py record submission_01 board_01 --suite suite_6_8   # full search replay
  python3 cli.py visualise                        # http://localhost:8000
  python3 cli.py list

Mac mini (event timing, see README):
  python3 cli.py calibrate --suite suite_8_8 --hours 8
  python3 cli.py rank --suite suite_8_8 --mode in-event
  python3 cli.py rank --suite suite_8_8 --mode post-event
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def cmd_generate(args):
    from zipcomp.factory import generate_suites
    only = args.suites.split(",") if args.suites else None
    generate_suites(only, time_baselines_too=not args.skip_baselines)


def cmd_check(args):
    from zipcomp.loader import validate_submission
    from zipcomp.paths import list_submissions
    failed = 0
    for s in args.submissions or list_submissions():
        problems = validate_submission(s)
        if problems:
            failed += 1
            print(f"REJECTED  {s}")
            for p in problems:
                print(f"            - {p}")
        else:
            print(f"accepted  {s}")
    if args.game:
        from zipcomp.selfcheck import run
        print(f"\ngame/engine self-check on {args.suite}:")
        problems = run(args.suite)
        for p in problems:
            print(f"  - {p}")
        failed += bool(problems)
    if failed:
        raise SystemExit(1)


def cmd_arena(args):
    if args.stability:
        from arena.stability import run_stability
        run_stability(extra=args.extra, workers=args.workers, max_expansions=args.max_expansions,
                      time_limit=args.time_limit,
                      suites=args.suites.split(",") if args.suites else None,
                      submissions=args.submissions.split(",") if args.submissions else None)
        return
    from arena.run import run_arena
    run_arena(
        submissions=args.submissions.split(",") if args.submissions else None,
        suites=args.suites.split(",") if args.suites else None,
        boards=args.boards.split(",") if args.boards else None,
        runs=args.runs,
        time_limit=args.time_limit,
        max_expansions=args.max_expansions,
        replays=not args.no_replays,
        workers=args.workers or 1,
    )


def cmd_leaderboard(args):
    from arena.levels import run_leaderboard
    run_leaderboard(submissions=args.submissions.split(",") if args.submissions else None,
                    workers=args.workers, noise=args.noise, timing=not args.no_timing)


def cmd_record(args):
    from zipcomp.record import record_match
    info = record_match(args.submission, args.board, args.suite, path_only=args.path_only,
                        max_expansions=args.max_expansions, time_limit=args.time_limit)
    print(f"{args.submission} vs {args.board} ({args.suite}): {info['status']}, "
          f"{info['expansions']} expansions -> {info['path']}")


def cmd_visualise(args):
    from visualiser.server import main as vis_main
    os.environ["PORT"] = str(args.port)
    vis_main()


def cmd_list(_args):
    from zipcomp.factory import suite_weights
    from zipcomp.paths import list_suites, list_submissions
    weights = suite_weights()
    print("suites:", ", ".join(f"{s} (w={weights.get(s, '?')})" for s in list_suites()) or "(none)")
    print("submissions:", ", ".join(list_submissions()) or "(none)")


def cmd_rank(args):
    if args.mode in ("in-event", "during", "during-event"):
        from ranking.during_event.rank import main as rank_main
    elif args.mode in ("post-event", "post"):
        from ranking.post_event.rank import main as rank_main
    else:
        raise SystemExit("mode must be in-event or post-event")
    sys.argv = ["rank.py", "--set", args.suite] + (["--only", args.only] if args.only else [])
    rank_main()


def cmd_calibrate(args):
    from ranking.pre_event.calibrate import main as cal_main
    argv = ["calibrate.py", "--set", args.suite]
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


def main():
    from zipcomp.engine import engine_config
    cfg = engine_config()
    max_exp = int(cfg.get("max_expansions", 200_000))
    tl = float(cfg.get("time_limit", 10.0))

    ap = argparse.ArgumentParser(description="Zip AI Search competition")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="(re)build testcases/suite_N_K/ from testcases/suites.json")
    g.add_argument("--suites", help="comma-separated suite names (default: all in suites.json)")
    g.add_argument("--skip-baselines", action="store_true")
    g.set_defaults(func=cmd_generate)

    ch = sub.add_parser("check", help="validate submissions against the Cost contract")
    ch.add_argument("submissions", nargs="*", help="submission_NN (default: all)")
    ch.add_argument("--game", action="store_true",
                    help="also self-check game rules, engine completeness and the validator")
    ch.add_argument("--suite", default="suite_6_8", help="suite for --game (keep it small)")
    ch.set_defaults(func=cmd_check)

    a = sub.add_parser("arena", help="run submissions against each other -> arena/output/")
    a.add_argument("--submissions", help="comma-separated submission_NN (default: all accepted)")
    a.add_argument("--suites", help="comma-separated suite_N_K (default: all)")
    a.add_argument("--boards", help="comma-separated board ids (default: all)")
    a.add_argument("--runs", type=int, default=int(cfg.get("arena_runs", 1)),
                   help="timed runs per board; the median time is reported")
    a.add_argument("--time-limit", type=float, default=tl)
    a.add_argument("--max-expansions", type=int, default=max_exp)
    a.add_argument("--no-replays", action="store_true", help="don't refresh path replays in submissions/*/logs/")
    a.add_argument("--stability", action="store_true",
                   help="difficulty + ladder-reliability study on committed and extra boards -> arena/output/stability.md")
    a.add_argument("--extra", type=int, default=40, help="--stability: extra boards per suite (fresh seeds)")
    a.add_argument("--workers", type=int,
                   help="parallel processes (--stability default: cores - 2; plain arena default 1 = clean timings)")
    a.set_defaults(func=cmd_arena)

    lb = sub.add_parser("leaderboard", help="levels cleared (expansion caps) + time ratio -> arena/output/leaderboard.md")
    lb.add_argument("--submissions", help="comma-separated submission_NN (default: all accepted)")
    lb.add_argument("--workers", type=int, help="parallel processes for the (untimed) level check")
    lb.add_argument("--noise", type=int, default=0,
                    help="repeat the timing phase N times per submission and report the ratio spread")
    lb.add_argument("--no-timing", action="store_true", help="levels only, skip the time ratio")
    lb.set_defaults(func=cmd_leaderboard)

    rec = sub.add_parser("record", help="write a full search replay into submissions/<id>/logs/")
    rec.add_argument("submission")
    rec.add_argument("board")
    rec.add_argument("--suite", required=True)
    rec.add_argument("--max-expansions", type=int, default=max_exp)
    rec.add_argument("--time-limit", type=float, default=tl)
    rec.add_argument("--path-only", action="store_true", help="header + final path only")
    rec.set_defaults(func=cmd_record)

    v = sub.add_parser("visualise", help="local replay viewer")
    v.add_argument("--port", type=int, default=8000)
    v.set_defaults(func=cmd_visualise)

    ls = sub.add_parser("list", help="show suites (with weights) and submissions")
    ls.set_defaults(func=cmd_list)

    k = sub.add_parser("rank", help="[Mac mini] timed leaderboard on one suite")
    k.add_argument("--suite", required=True)
    k.add_argument("--mode", default="in-event", help="in-event | post-event")
    k.add_argument("--only", help="comma-separated submission_NN")
    k.set_defaults(func=cmd_rank)

    c = sub.add_parser("calibrate", help="[Mac mini] all-day pre-event calibration")
    c.add_argument("--suite", required=True)
    c.add_argument("--hours", type=float)
    c.add_argument("--minutes", type=float)
    c.add_argument("--cycle-sleep", type=float)
    c.add_argument("--purge", action="store_true")
    c.set_defaults(func=cmd_calibrate)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

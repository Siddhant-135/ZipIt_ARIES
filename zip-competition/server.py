"""Minimal competition website (Python stdlib only).

  python server.py            -> http://localhost:8000

API
  GET  /api/boards                      test suite (solutions stripped)
  POST /api/submit   {name, search_code, tiebreaker_code?}
                                        save submission, run benchmark, return results
  GET  /api/results                     list of result summaries
  POST /api/record   {algorithm, board} record algorithm X vs board Y to replays/
  GET  /api/replays                     list stored replays
  GET  /api/replay/stream?file=..&fps=..
                                        Server-Sent Events: streams the stored JSONL
                                        replay line by line at the requested rate

Submissions are executed in a subprocess with a timeout. That isolates crashes
and hangs but is NOT a security sandbox; run it in a container for an open event.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
SUBMISSIONS = os.path.join(HERE, "submissions")
TIEBREAKERS = os.path.join(HERE, "tiebreakers")
RESULTS = os.path.join(HERE, "results")
REPLAYS = os.path.join(HERE, "replays")
SUITE = os.path.join(HERE, "testcases", "boards.json")
NAME_RE = re.compile(r"^[A-Za-z0-9_\-]{1,40}$")
BENCH_TIMEOUT = 900


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=os.path.join(HERE, "web"), **kw)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))

    # ---- helpers -----------------------------------------------------------
    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}")

    # ---- routes ------------------------------------------------------------
    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path == "/api/boards":
            with open(SUITE) as f:
                data = json.load(f)
            for b in data["boards"]:
                b.pop("reference_solution", None)
            return self._json(data)
        if url.path == "/api/results":
            out = []
            for fn in sorted(os.listdir(RESULTS)) if os.path.isdir(RESULTS) else []:
                if fn.endswith(".json") and not fn.startswith("_"):
                    with open(os.path.join(RESULTS, fn)) as f:
                        out.append(json.load(f))
            return self._json(out)
        if url.path == "/api/algorithms":
            names = sorted(fn[:-3] for fn in os.listdir(SUBMISSIONS) if fn.endswith(".py"))
            tbs = sorted(fn[:-3] for fn in os.listdir(TIEBREAKERS) if fn.endswith(".py"))
            return self._json({"algorithms": names, "tiebreakers": tbs})
        if url.path == "/api/replays":
            files = sorted(fn for fn in os.listdir(REPLAYS) if fn.endswith(".jsonl")) if os.path.isdir(REPLAYS) else []
            return self._json(files)
        if url.path == "/api/replay/stream":
            return self._stream(q.get("file", [""])[0], float(q.get("fps", ["30"])[0]))
        return super().do_GET()

    def do_POST(self):
        url = urlparse(self.path)
        try:
            body = self._body()
        except json.JSONDecodeError:
            return self._json({"error": "invalid JSON"}, 400)
        if url.path == "/api/submit":
            return self._submit(body)
        if url.path == "/api/record":
            return self._record(body)
        return self._json({"error": "not found"}, 404)

    def _submit(self, body):
        name = body.get("name", "")
        code = body.get("search_code", "")
        if not NAME_RE.match(name) or not code.strip():
            return self._json({"error": "need a name [A-Za-z0-9_-] and search_code"}, 400)
        path = os.path.join(SUBMISSIONS, f"{name}.py")
        with open(path, "w") as f:
            f.write(code)
        tb_path = os.path.join(TIEBREAKERS, "greater_ij.py")
        if body.get("tiebreaker_code", "").strip():
            tb_path = os.path.join(TIEBREAKERS, f"{name}_tb.py")
            with open(tb_path, "w") as f:
                f.write(body["tiebreaker_code"])
        out = os.path.join(RESULTS, f"{name}.json")
        cmd = [sys.executable, os.path.join(HERE, "benchmark.py"), path, "--tiebreaker", tb_path,
               "--runs", str(int(body.get("runs", 5))), "--out", out]
        try:
            proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=BENCH_TIMEOUT)
        except subprocess.TimeoutExpired:
            return self._json({"error": f"benchmark exceeded {BENCH_TIMEOUT}s"}, 408)
        if proc.returncode != 0:
            return self._json({"error": proc.stderr[-4000:]}, 400)
        with open(out) as f:
            result = json.load(f)
        result["log"] = proc.stdout
        return self._json(result)

    def _record(self, body):
        algo, board = body.get("algorithm", ""), body.get("board", "")
        own_tb = os.path.exists(os.path.join(TIEBREAKERS, f"{algo}_tb.py"))
        tb = body.get("tiebreaker") or (f"{algo}_tb" if own_tb else "greater_ij")
        if not (NAME_RE.match(algo) and NAME_RE.match(board) and NAME_RE.match(tb)):
            return self._json({"error": "bad algorithm/board/tiebreaker name"}, 400)
        cmd = [sys.executable, os.path.join(HERE, "record_match.py"),
               os.path.join(SUBMISSIONS, f"{algo}.py"), board,
               "--tiebreaker", os.path.join(TIEBREAKERS, f"{tb}.py")]
        try:
            proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return self._json({"error": "recording timed out"}, 408)
        if proc.returncode != 0:
            return self._json({"error": proc.stderr[-4000:]}, 400)
        return self._json({"message": proc.stdout.strip(), "replays": sorted(os.listdir(REPLAYS))})

    def _stream(self, fname, fps):
        path = os.path.join(REPLAYS, os.path.basename(fname))
        if not fname.endswith(".jsonl") or not os.path.exists(path):
            return self._json({"error": "replay not found"}, 404)
        delay = 1.0 / max(fps, 0.5)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            with open(path) as f:
                for line in f:
                    self.wfile.write(b"data: " + line.strip().encode() + b"\n\n")
                    self.wfile.flush()
                    if '"type":"expand"' in line:
                        time.sleep(delay)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    port = int(os.environ.get("PORT", 8000))
    for d in (RESULTS, REPLAYS):
        os.makedirs(d, exist_ok=True)
    print(f"Zip competition server on http://localhost:{port}")
    ThreadingHTTPServer(("", port), Handler).serve_forever()


if __name__ == "__main__":
    main()

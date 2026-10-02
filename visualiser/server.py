"""Local visualiser: pick a submission and a board, record if needed, stream.

  python3 cli.py visualise
  python3 -m visualiser.server
"""

from __future__ import annotations

import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from zipcomp.paths import (  # noqa: E402
    list_sets,
    list_submissions,
    set_boards_path,
    submission_dir,
)
from zipcomp.record import record_match  # noqa: E402


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=os.path.join(HERE, "web"), **kw)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))

    def _serve_file(self, name: str, content_type: str):
        path = os.path.join(HERE, "web", name)
        if not os.path.isfile(path):
            return self._json({"error": f"missing {name}"}, 404)
        body = open(path, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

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

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path in ("/", "/index.html"):
            return self._serve_file("index.html", "text/html; charset=utf-8")
        if url.path == "/app.js":
            return self._serve_file("app.js", "application/javascript; charset=utf-8")
        if url.path == "/api/sets":
            return self._json(list_sets())
        if url.path == "/api/submissions":
            return self._json(list_submissions())
        if url.path == "/api/boards":
            set_name = q.get("set", ["set_01"])[0]
            try:
                data = json.loads(open(set_boards_path(set_name)).read())
            except (FileNotFoundError, ValueError) as e:
                return self._json({"error": str(e)}, 404)
            for b in data.get("boards", []):
                b.pop("reference_solution", None)
            return self._json(data)
        if url.path == "/api/replays":
            set_name = q.get("set", [None])[0]
            files = []
            for name in list_submissions():
                logs = os.path.join(submission_dir(name), "logs")
                if not os.path.isdir(logs):
                    continue
                for fn in sorted(os.listdir(logs)):
                    if fn.endswith(".jsonl"):
                        if set_name and f"__{set_name}__" not in fn:
                            continue
                        files.append({"submission": name, "file": fn, "path": f"{name}/{fn}"})
            return self._json(files)
        if url.path == "/api/replay/stream":
            mode = q.get("mode", ["solution"])[0]
            stride = max(1, int(q.get("stride", ["1"])[0]))
            return self._stream(
                q.get("file", [""])[0],
                mode=mode,
                stride=stride,
            )
        return super().do_GET()

    def do_POST(self):
        url = urlparse(self.path)
        try:
            body = self._body()
        except json.JSONDecodeError:
            return self._json({"error": "invalid JSON"}, 400)
        if url.path == "/api/record":
            return self._record(body)
        return self._json({"error": "not found"}, 404)

    def _record(self, body):
        sub, board, set_name = body.get("submission", ""), body.get("board", ""), body.get("set", "set_01")
        try:
            info = record_match(sub, board, set_name)
        except Exception as e:
            return self._json({"error": str(e)}, 400)
        return self._json({"message": f"{info['status']} {info['expansions']} expansions -> {info['path']}",
                           "file": os.path.basename(info["path"]),
                           "path": f"{sub}/{os.path.basename(info['path'])}"})

    def _replay_path(self, token: str) -> str | None:
        token = token.replace("\\", "/")
        parts = token.split("/", 1)
        if len(parts) != 2 or not parts[1].endswith(".jsonl"):
            return None
        path = os.path.join(submission_dir(parts[0]), "logs", os.path.basename(parts[1]))
        return path if os.path.isfile(path) else None

    def _sse(self, line: str):
        self.wfile.write(b"data: " + line.encode() + b"\n\n")
        self.wfile.flush()

    def _stream(self, token, mode: str = "solution", stride: int = 1):
        path = self._replay_path(token)
        if path is None:
            return self._json({"error": "replay not found"}, 404)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            if mode == "solution":
                self._stream_solution(path)
            else:
                self._stream_search(path, stride)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _stream_solution(self, path: str):
        """Send header, path frames, and end as fast as possible; client paces playback."""
        header = end = None
        with open(path) as f:
            for line in f:
                obj = json.loads(line)
                if obj.get("type") == "header":
                    header = obj
                elif obj.get("type") == "end":
                    end = obj
        if not header:
            return
        self._sse(json.dumps(header, separators=(",", ":")))
        sol = (end or {}).get("solution") if end else None
        if not sol:
            self._sse(json.dumps({"type": "end", "status": "no_solution", "solution": None, "stats": {}},
                                 separators=(",", ":")))
            self._sse(json.dumps({"type": "stream_end"}, separators=(",", ":")))
            return
        total = len(sol)
        for i in range(1, total + 1):
            frame = {"type": "path", "cells": sol[:i], "final": i == total, "index": i, "total": total}
            self._sse(json.dumps(frame, separators=(",", ":")))
        if end:
            self._sse(json.dumps(end, separators=(",", ":")))
        self._sse(json.dumps({"type": "stream_end"}, separators=(",", ":")))

    def _stream_search(self, path: str, stride: int):
        """Stream search events quickly; client paces expand frames."""
        expand_i = 0
        total_expansions = 0
        with open(path) as f:
            for line in f:
                raw = line.strip()
                if not raw:
                    continue
                if '"type":"expand"' in raw:
                    expand_i += 1
                    total_expansions = expand_i
        expand_i = 0
        with open(path) as f:
            for line in f:
                raw = line.strip()
                if not raw:
                    continue
                if '"type":"expand"' in raw:
                    expand_i += 1
                    if (expand_i - 1) % stride != 0:
                        continue
                    try:
                        obj = json.loads(raw)
                        obj["expand_index"] = expand_i
                        obj["expand_total"] = total_expansions
                        raw = json.dumps(obj, separators=(",", ":"))
                    except json.JSONDecodeError:
                        pass
                self._sse(raw)
        self._sse(json.dumps({"type": "stream_end"}, separators=(",", ":")))


def main():
    port = int(os.environ.get("PORT", 8000))
    web = os.path.join(HERE, "web")
    if not os.path.isfile(os.path.join(web, "app.js")):
        raise SystemExit(f"visualiser web assets missing under {web}")
    print(f"Zip visualiser on http://localhost:{port}")
    print("  (from zip-competition/:  python3 cli.py visualise   or   python3 server.py)")
    ThreadingHTTPServer(("", port), Handler).serve_forever()


if __name__ == "__main__":
    main()

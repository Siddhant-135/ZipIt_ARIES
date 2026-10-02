"""Local visualiser: pick a submission and a board, record if needed, stream.

  python3 cli.py visualise
  python3 -m visualiser.server
"""

from __future__ import annotations

import json
import os
import sys
import time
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
            return self._stream(q.get("file", [""])[0], float(q.get("fps", ["30"])[0]))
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

    def _stream(self, token, fps):
        # token is "submission_01/file.jsonl"
        token = token.replace("\\", "/")
        parts = token.split("/", 1)
        if len(parts) != 2 or not parts[1].endswith(".jsonl"):
            return self._json({"error": "replay not found"}, 404)
        path = os.path.join(submission_dir(parts[0]), "logs", os.path.basename(parts[1]))
        if not os.path.isfile(path):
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
    print(f"Zip visualiser on http://localhost:{port}")
    ThreadingHTTPServer(("", port), Handler).serve_forever()


if __name__ == "__main__":
    main()

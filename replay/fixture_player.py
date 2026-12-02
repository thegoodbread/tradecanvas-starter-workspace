"""Serve a verified fixture recording and compiled TradeCanvas UI using Python alone."""
import gzip
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def serve(directory, port=5173):
    with gzip.open(directory / "session.json.gz", "rt") as stream:
        recording = json.load(stream)

    class Player(SimpleHTTPRequestHandler):
        def do_GET(self):
            url = urlsplit(self.path)
            if url.path != "/api/replay":
                return super().do_GET()
            try:
                i = int(parse_qs(url.query).get("index", [recording["initial"]])[0])
            except ValueError:
                return self.send_error(400)
            i = max(0, min(i, len(recording["frames"]) - 1))
            frame = dict(recording["frames"][i], bars=recording["bars"][:i + 1])
            data = json.dumps(frame).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    handler = partial(Player, directory=str(directory / "dist"))
    print(f"Verified fixture replay at http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


if __name__ == "__main__":
    import sys
    serve(Path(__file__).resolve().parent, int(sys.argv[1]) if len(sys.argv) > 1 else 5173)

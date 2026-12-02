"""Package replay responses only after the browser check has passed."""
import gzip
import json
import shutil
import sys
from pathlib import Path
from urllib.request import urlopen

def fetch(query=""):
    with urlopen("http://127.0.0.1:5173/api/replay" + query) as response:
        return json.load(response)

def package(dest):
    dest.mkdir()
    initial = fetch()
    frames = []
    bars = []
    for i in range(initial["last"] + 1):
        frame = fetch(f"?index={i}")
        observed = frame.pop("bars")
        assert observed[:-1] == bars
        bars.append(observed[-1])
        frames.append(frame)
    with gzip.open(dest / "session.json.gz", "wt") as stream:
        json.dump(dict(bars=bars, frames=frames, initial=initial["index"]), stream)
    shutil.copytree("dist", dest / "dist")
    shutil.copy("replay/fixture_player.py", dest)

if __name__ == "__main__":
    package(Path(sys.argv[1]))

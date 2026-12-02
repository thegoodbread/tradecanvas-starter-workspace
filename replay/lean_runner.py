"""Materialize an isolated local LEAN input and verify every returned clock tick."""
import itertools
import json
import os
import subprocess
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "quantconnect/lean@sha256:24e21ed576336cf0be9282acbafe7f2744b724482f3131bfbf908c0c2973e788"


def day(bar):
    return datetime.fromtimestamp(bar["time"], timezone.utc).date().isoformat()


def run_lean(bars, quotes, expiry, hold):
    by_time = defaultdict(list)
    for quote in quotes:
        by_time[quote["time"]].append(quote)
    with tempfile.TemporaryDirectory(dir=ROOT / ".replay") as directory:
        run = Path(directory)
        session = dict(start=day(bars[0]), end=day(bars[-1]), symbol=bars[0]["symbol"],
                       expiry=expiry, hold=hold)
        (run / "session.json").write_text(json.dumps(session))
        for date, observations in itertools.groupby(bars, day):
            with (run / (date + ".jsonl")).open("w") as stream:
                for bar in observations:
                    stream.write(json.dumps(dict(bar=bar, quotes=by_time[bar["time"]])) + "\n")
        args = ["docker", "run", "--rm", "--network=none", "--pull=never",
                "-v", f"{ROOT / 'lean'}:/lab/lean:ro", "-v", f"{ROOT / 'replay'}:/lab/replay:ro",
                "-v", f"{run}:/run/lab", os.getenv("LEAN_IMAGE", IMAGE),
                "--environment", "backtesting", "--algorithm-language", "Python",
                "--algorithm-type-name", "SweepReplay", "--algorithm-location", "/lab/lean/main.py",
                "--data-folder", "/Lean/Data", "--results-destination-folder", "/run/lab"]
        subprocess.run(args, check=True)
        frames = [json.loads(line) for line in (run / "frames.jsonl").read_text().splitlines()]
        if [f["time"] for f in frames] != [b["time"] for b in bars]:
            raise RuntimeError("Incomplete or misaligned LEAN session")
        return [f["setups"] for f in frames]

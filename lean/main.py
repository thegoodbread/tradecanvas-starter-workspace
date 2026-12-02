"""Drive the strategy with LEAN's UTC clock and local, completed tape minutes."""
from AlgorithmImports import PythonData, QCAlgorithm, Resolution, SubscriptionDataSource, SubscriptionTransportMedium, TimeZones
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sys

sys.path.insert(0, "/lab/replay")
from engine import snapshot

RUN = Path("/run/lab")


class TapeMinute(PythonData):
    def get_source(self, config, date, is_live_mode):
        if is_live_mode:
            raise ValueError("Options Strategy Lab only accepts historical data")
        return SubscriptionDataSource(str(RUN / (date.strftime("%Y-%m-%d") + ".jsonl")),
                                      SubscriptionTransportMedium.LOCAL_FILE)

    def reader(self, config, line, date, is_live_mode):
        if not line.strip():
            return None
        observation = json.loads(line)
        bar = observation["bar"]
        point = TapeMinute()
        point.symbol = config.symbol
        end = datetime.fromtimestamp(bar["time"], timezone.utc).replace(tzinfo=None)
        point.time = end - timedelta(minutes=1)
        point.end_time = end
        point.value = bar["close"]
        point["observation"] = line
        return point


class SweepReplay(QCAlgorithm):
    def initialize(self):
        self.config = json.loads((RUN / "session.json").read_text())
        self.set_time_zone(TimeZones.UTC)
        for method, key in [(self.set_start_date, "start"), (self.set_end_date, "end")]:
            date = datetime.fromisoformat(self.config[key])
            method(date.year, date.month, date.day)
        self.clock = self.add_data(TapeMinute, self.config["symbol"], Resolution.MINUTE,
                                   TimeZones.UTC, False).symbol
        self.bars = []
        self.quotes = []
        self.ledger = (RUN / "frames.jsonl").open("x")

    def on_data(self, data):
        if not data.contains_key(self.clock):
            return
        observation = json.loads(data[self.clock]["observation"])
        bar = observation["bar"]
        now = int(self.utc_time.replace(tzinfo=timezone.utc).timestamp())
        if now != bar["time"]:
            raise ValueError(f"LEAN clock {now} does not match tape close {bar['time']}")
        self.bars.append(bar)
        self.quotes.extend(observation["quotes"])
        frame = snapshot(self.bars, self.quotes, len(self.bars) - 1,
                         self.config["expiry"], self.config["hold"])
        self.ledger.write(json.dumps({"time": now, "setups": frame["setups"]}) + "\n")

    def on_end_of_algorithm(self):
        self.ledger.close()

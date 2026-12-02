"""Shared closed-bar signal rule. Rows use end-of-minute UTC timestamps."""
def signal(history, bar):
    if len(history) < 20:
        return None
    level = min(row["low"] for row in history[-20:])
    if bar["low"] < level < bar["close"] and bar["close"] > bar["open"]:
        return {"level": level, "stop": bar["low"], "time": bar["time"],
                "timeout": bar["time"] + 5 * 60}

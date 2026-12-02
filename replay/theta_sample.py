"""Import selected SPY members of ThetaData's public real-market sample ZIP."""
import csv
import io
import math
import json
import tempfile
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import struct
import subprocess
import zipfile
import zlib

URL = "https://thetadata.net/docs/sample_data.zip"


def remote_range(start, end):
    span = f"{start}-{end}"
    expected = int(end) if start == "" else end-start+1
    result = subprocess.run(["curl", "-fsSL", "--retry", "3", "--connect-timeout", "10", "--max-time", "90",
                             "--max-filesize", str(expected), "-r", span,
                             URL+"?part="+span], check=True, capture_output=True)
    if len(result.stdout) != expected:
        raise ValueError(f"Expected {expected} bytes for range {span}")
    return result.stdout


def directory():
    tail = remote_range("", 65536)
    end = tail.rindex(b"PK\x05\x06")
    size = struct.unpack_from("<I", tail, end + 12)[0]
    offset = struct.unpack_from("<I", tail, end + 16)[0]
    # zipfile can read a standalone central directory if its relative offset is zero.
    mini = bytearray(remote_range(offset, offset+size-1) + tail[end:])
    struct.pack_into("<I", mini, size+16, 0)
    return {i.filename: i for i in zipfile.ZipFile(io.BytesIO(mini)).infolist()}


def records(info):
    start = info.header_offset
    header = remote_range(start, start+29)
    name_len, extra_len = struct.unpack_from("<HH", header, 26)
    data = start+30+name_len+extra_len
    # Stream fixed-size ranges so the 289 MB quote CSV is never materialized.
    decoder = zlib.decompressobj(-15)
    carry = b""
    crc = count = 0
    def lines():
        nonlocal carry, crc, count
        for offset in range(0, info.compress_size, 1024*1024):
            stop = min(offset+1024*1024, info.compress_size)
            chunk = remote_range(data+offset, data+stop-1)
            if len(chunk)!=stop-offset: raise ValueError("Incomplete ZIP range")
            block = decoder.decompress(chunk)
            crc = zlib.crc32(block,crc)
            count += len(block)
            parts = (carry+block).split(b"\n")
            carry = parts.pop()
            for line in parts: yield line.decode("utf8")
        if carry: yield carry.decode("utf8")
        if not decoder.eof or count!=info.file_size or crc!=info.CRC:
            raise ValueError("ZIP verification failed for "+info.filename)
    return csv.DictReader(lines())

ET = ZoneInfo("America/New_York")
DAY = "2025-08-19"
EXPIRY = "2025-08-20"
MEMBERS = ["td_sample/STOCK/ohlc.csv", "td_sample/OPTION/SPY/ohlc/20250820_ohlc.csv",
           "td_sample/OPTION/SPY/SPY_quote_1m.csv"]


def seconds(timestamp):
    return int(datetime.fromisoformat(timestamp).replace(tzinfo=ET).timestamp())


def call_risk(spot, strike, years, mid):
    """European midpoint IV, zero carry; theta per day and vega per vol point."""
    if not max(0,spot-strike)<mid<spot: return None
    root = math.sqrt(years)
    log_m = math.log(spot/strike)
    cdf = lambda x: .5*math.erfc(-x/math.sqrt(2))
    lo, hi = .00001, 8.
    for _ in range(32):
        vol = (lo+hi)/2
        d1 = log_m/(vol*root)+vol*root/2
        premium = spot*cdf(d1)-strike*cdf(d1-vol*root)
        if premium<mid: lo=vol
        else: hi=vol
    if abs(mid-premium)>.001: return None
    density = math.exp(-.5*d1*d1)/math.sqrt(2*math.pi)
    return dict(iv=vol,delta=cdf(d1),gamma=density/(spot*vol*root),
                theta=-spot*density*vol/(2*root*365),vega=spot*density*root/100)


def save_csv(path, rows):
    with path.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def ingest(dest):
    if dest.exists(): raise FileExistsError(dest)
    files=directory()
    bars={}
    for r in records(files[MEMBERS[0]]):
        if r["timestamp"][:10]!=DAY or not "09:30"<=r["timestamp"][11:16]<"16:00": continue
        t=seconds(r["timestamp"])+60
        bars[t]=dict(symbol="SPY",time=t,**{k:float(r[k]) for k in ("open","high","low","close")})
    times=sorted(bars)
    if len(times)!=390 or any(b-a!=60 for a,b in zip(times,times[1:])):
        raise ValueError("Expected 390 consecutive regular-session bars")
    volumes={}
    for r in records(files[MEMBERS[1]]):
        if r["right"]=="CALL" and r["expiration"]==EXPIRY:
            volumes[float(r["strike"]),seconds(r["timestamp"])+60]=int(r["volume"])
    quotes=[]
    expiry_time=seconds(EXPIRY+"T16:00:00")
    for r in records(files[MEMBERS[2]]):
        if r["symbol"]!="SPY" or r["expiration"]!=EXPIRY or r["right"]!="CALL": continue
        t=seconds(r["timestamp"])
        if t not in bars: continue
        strike=float(r["strike"])
        spot=bars[t]["close"]
        # Keep contracts near the observed spot, including candidates for the covered leg.
        bid,ask=float(r["bid"]),float(r["ask"])
        if not 0<bid<=ask or abs(strike-spot)>25: continue
        risk=call_risk(spot,strike,(expiry_time-t)/(365*86400),(bid+ask)/2)
        # Retain executable quotes for exits when IV is undefined.
        quotes.append(dict(symbol="SPY",time=t,expiry=EXPIRY,strike=strike,right="C",
                           bid=bid,ask=ask,size=min(int(r["bid_size"]),int(r["ask_size"])),
                           volume=volumes.get((strike,t),0),**(risk or dict.fromkeys(
                           ("iv","delta","gamma","theta","vega"),0))))
    if not quotes: raise ValueError("No matched SPY call quotes")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage=Path(tmp)/"session"
        stage.mkdir()
        save_csv(stage/"bars.csv",[bars[t] for t in times])
        save_csv(stage/"quotes.csv",sorted(quotes,key=lambda q:(q["time"],q["strike"])))
        meta=dict(source="ThetaData sample · SPY · 2025-08-19 · modeled IV/Greeks",
                  url=URL,date=DAY,expiry=EXPIRY,bar_count=len(times),quote_count=len(quotes),
                  members={n:format(files[n].CRC,"08x") for n in MEMBERS})
        (stage/"source.json").write_text(json.dumps(meta,indent=2))
        os.rename(stage,dest)
        print(json.dumps(meta))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("dest",type=Path)
    ingest(parser.parse_args().dest)

"""Import a single regular session from a running Theta Terminal v3."""
import argparse
import csv
import io
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo

def fetch(endpoint, params):
    url="http://127.0.0.1:25503/v3/"+endpoint+"?"+urlencode({**params,"interval":"1m","format":"csv"})
    with urlopen(url,timeout=120) as response:
        return list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig"))))

def stamp(row):
    value=datetime.fromisoformat(row["timestamp"])
    if value.tzinfo is None: value=value.replace(tzinfo=ZoneInfo("America/New_York"))
    return int(value.timestamp())

def key(row,delay=0):
    return (row["expiration"],float(row["strike"]),row["right"],stamp(row)+delay)

def save(path,rows):
    with path.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def ingest(symbol,date,expiration,dest):
    common=dict(symbol=symbol,date=date)
    options=dict(**common,expiration=expiration,right="call")
    bars=[dict(symbol=symbol,time=stamp(r)+60,**{k:r[k] for k in ("open","high","low","close")})
          for r in fetch("stock/history/ohlc",common)]
    sizes={key(r):r for r in fetch("option/history/quote",options)}
    volumes={key(r,60):r for r in fetch("option/history/ohlc",options)}
    quotes=[]
    for r in fetch("option/history/greeks/all",options):
        k=key(r)
        nbbo=sizes.get(k)
        if not nbbo or any(float(nbbo[f])!=float(r[f]) for f in ("bid","ask")): continue
        quotes.append(dict(symbol=symbol,time=k[-1],expiry=k[0],strike=k[1],right="C",
                      bid=r["bid"],ask=r["ask"],size=min(int(nbbo["bid_size"]),int(nbbo["ask_size"])),
                      volume=volumes.get(k,{}).get("volume",0),iv=r["implied_vol"],
                      **{f:r[f] for f in ("delta","gamma","theta","vega")}))
    if not quotes or not bars: raise ValueError("No aligned bars and option snapshots")
    dest.mkdir(parents=True,exist_ok=False)
    save(dest/"bars.csv",bars)
    save(dest/"quotes.csv",quotes)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ["symbol","date","expiration"]: p.add_argument(name)
    p.add_argument("dest",type=Path)
    ingest(**vars(p.parse_args()))

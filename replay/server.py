import json
import os
from http.server import SimpleHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from csv_tape import read
from engine import snapshot, eligible
from lean_runner import run_lean
from strategy import signal

root=Path(__file__).resolve().parents[1]
source=Path(os.environ.get("TAPE_DIR",root/"fixtures"))
symbol=os.getenv("UNDERLYING","SPY")
expiry=os.getenv("OPTION_EXPIRY","2025-02-04")
hold=int(os.getenv("HOLD_MINUTES","30"))
csv_only=os.getenv("REPLAY_CSV_ONLY")=="1"
if not csv_only:
    import duckdb
    db=duckdb.connect()
cache=root/".replay"
cache.mkdir(exist_ok=True)
def load(table):
    if csv_only: return read(source/(table+".csv"),symbol)
    source_file=str(source/(table+".csv"))
    output=str(cache/(table+".parquet"))
    db.read_csv(source_file).filter("symbol = '"+symbol.replace("'","''")+"'").order("time").write_parquet(output)
    cursor=db.execute("SELECT * FROM read_parquet(?) ORDER BY time",[output])
    return [dict(zip([c[0] for c in cursor.description],row)) for row in cursor.fetchall()]
bars,quotes=load("bars"),load("quotes")
for q in quotes: q["expiry"]=str(q["expiry"])
if not bars: raise ValueError("No bars for configured underlying")
engine=os.getenv("REPLAY_ENGINE","lean")
if engine not in {"lean","python"}: raise ValueError("REPLAY_ENGINE must be lean or python")
lean_frames=run_lean(bars,quotes,expiry,hold) if engine=="lean" else None
start=next((i for i,b in enumerate(bars) if signal(bars[max(0,i-20):i],b)),0)
manifest_path=source/"source.json"
source_label=json.loads(manifest_path.read_text())["source"] if manifest_path.exists() else ("Synthetic fixture" if source.resolve()==(root/"fixtures").resolve() else "Imported replay")
ui_dir=os.getenv("REPLAY_UI_DIR")
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=ui_dir,**kwargs)

    def do_GET(self):
        url=urlsplit(self.path)
        if url.path!="/api/replay":
            return super().do_GET() if ui_dir else self.send_error(404)
        try: i=int(parse_qs(url.query).get("index",[start])[0])
        except ValueError: return self.send_error(400)
        i=max(0,min(i,len(bars)-1))
        if lean_frames is None:
            payload=snapshot(bars,quotes,i,expiry,hold)
        else:
            now=bars[i]["time"]
            payload=dict(bars=bars[:i+1],setups=lean_frames[i],chain=[q for q in quotes if q["time"]==now],
                         index=i,last=len(bars)-1,hold=hold,expiry=expiry,symbol=symbol)
        payload["engine"]="LEAN" if lean_frames is not None else "Python"
        payload["storage"]="CSV" if csv_only else "DuckDB / Parquet"
        payload["source"]=source_label
        candidates=sorted(filter(eligible,(q for q in payload["chain"] if q["expiry"]==expiry)),key=lambda q:(abs(q["delta"]-.5),q["ask"]-q["bid"]))
        payload["candidate"]=next(iter(candidates),None)
        data=json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)
if __name__=="__main__": HTTPServer(("127.0.0.1",int(os.getenv("REPLAY_PORT","8174"))),Handler).serve_forever()

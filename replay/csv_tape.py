import csv

def read(path,symbol):
    with path.open() as stream:
        rows=[{k:(v if k in {"symbol","right","expiry"} else int(v) if k in {"time","size","volume"} else float(v))
              for k,v in row.items()} for row in csv.DictReader(stream) if row["symbol"]==symbol]
    return sorted(rows,key=lambda row:row["time"])

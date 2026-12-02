from collections import defaultdict
from strategy import signal

FEE = .65
SLIP = .01
QTY = 3
SCHEDULES = ("Confirmation", "Retest", "Pass")


def eligible(q):
    return (q["right"] == "C" and 0 < q["bid"] <= q["ask"]
            and (q["ask"]-q["bid"])/q["ask"] <= .12 and q["volume"] >= 50
            and q["size"] >= QTY and q["iv"] > 0 and .35 <= q["delta"] <= .65
            and q["gamma"] >= 0 and q["theta"] <= 0 and q["vega"] > 0)


def simulate(bars, chain, setup, entry, overlay, expiry, hold):
    events = []
    state = dict(entry=entry, management=overlay, status="Passed" if entry=="Pass" else "Waiting",
                 net=None, missed=0, tenfold=False, retained=False, events=events)
    if entry == "Pass":
        state["net"] = 0
        return state
    def log(t, label, price=None):
        events.append(dict(time=t,label=label,price=price))
    pending = entry == "Confirmation"
    cash = qty = short = targets = 0
    strike = short_strike = basis = risk = 0
    liquidate = False
    for b in bars:
        t = b["time"]
        if t <= setup["time"]:
            continue
        quotes = [q for q in chain[t] if q["expiry"] == expiry]
        if not qty:
            if t > setup["timeout"] or b["close"] <= setup["stop"]:
                state.update(status="Missed", missed=1, net=0)
                log(t,"Entry window closed")
                break
            if not pending:
                pending = b["low"] <= setup["level"] <= b["close"]
                if pending: log(t,"Retest confirmed")
                continue
            candidates = sorted(filter(eligible,quotes), key=lambda q:(abs(q["delta"]-.5),q["ask"]-q["bid"]))
            if not candidates: continue
            q = candidates[0]
            strike, basis, qty = q["strike"], q["ask"]+SLIP, QTY
            risk = qty*(basis*100+FEE)
            cash = -risk
            deadline = t+hold*60
            state.update(status="Open",contract=q,deadline=deadline)
            log(t,"Buy 3 long calls",round(basis,2))
            continue
        q = next((x for x in quotes if x["strike"]==strike and x["size"]>=qty and 0<x["bid"]<=x["ask"]),None)
        if t>=deadline or b["close"]<=setup["stop"]: liquidate=True
        if not q: continue
        bid = max(0,q["bid"]-SLIP)
        unit_r = (bid*100-FEE)/(basis*100+FEE)-1
        if q["bid"] >= basis*10: state["tenfold"]=True
        if state["tenfold"] and qty>short: state["retained"]=True
        if liquidate:
            cover = next((x for x in quotes if x["strike"]==short_strike and x["size"]>=short and 0<x["bid"]<=x["ask"]),None)
            if short and not cover: continue
            cash += qty*(100*bid-FEE)
            if short: cash -= short*(100*(cover["ask"]+SLIP)+FEE)
            log(t,f"Sell {qty} remaining long · hold/stop exit",round(bid,2))
            if short: log(t,"Buy back 1 short",round(cover["ask"]+SLIP,2))
            state.update(status="Closed",net=round(cash/risk,3))
            break
        if targets==0 and unit_r>=5:
            rich = sorted((x for x in quotes if x["strike"]>strike and x["right"]=="C"
                           and x["iv"]>=1.25*q["iv"] and 0<x["bid"]<=x["ask"] and x["size"]>=1),key=lambda x:x["strike"])
            if overlay=="Rich short" and rich:
                leg=rich[0]
                short_strike,short=leg["strike"],1
                cash+=100*(leg["bid"]-SLIP)-FEE
                log(t,"Sell 1 covered higher-strike call",round(leg["bid"]-SLIP,2))
            else:
                qty-=1
                cash+=100*bid-FEE
                log(t,"5R partial · sell 1",round(bid,2))
            targets=1
        if targets==1 and unit_r>=10:
            qty-=1
            cash+=100*bid-FEE
            log(t,"10R partial · sell 1",round(bid,2))
            targets=2
    return state


def snapshot(bars, quotes, index, expiry, hold):
    visible=bars[:index+1]
    chain=defaultdict(list)
    for q in quotes:
        if q["time"]<=visible[-1]["time"]: chain[q["time"]].append(q)
    setups=[]
    for i,b in enumerate(visible):
        s=signal(visible[max(0,i-20):i],b)
        if s:
            s["paths"]=[simulate(visible[i:],chain,s,e,m,expiry,hold) for e in SCHEDULES
                        for m in (("Partial profit","Rich short") if e!="Pass" else ("Partial profit",))]
            setups.append(s)
    return dict(bars=visible,setups=setups,chain=chain[visible[-1]["time"]],index=index,last=len(bars)-1,
                hold=hold,expiry=expiry,symbol=visible[-1]["symbol"])

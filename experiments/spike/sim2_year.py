import csv, gzip, sys, collections

path = sys.argv[1]
TRIG = 0.45
cells = 0
summer_share = []
down_cross = collections.Counter()
up_cross = collections.Counter()
first_down = collections.Counter()
flip7 = collections.Counter()
tot7 = collections.Counter()
refill7 = 0
dry_days = 0
frost = {th: collections.Counter() for th in (-2.2, -2.8, -3.9)}
ncells_by_date = collections.Counter()

def flush(series):
    global cells, refill7, dry_days
    if not series:
        return
    cells += 1
    summer = [s for d, s, t in series if "0601" <= d[4:] <= "0831" and s is not None]
    if summer:
        summer_share.append(sum(1 for s in summer if s < TRIG) / len(summer))
    season = [(d, s) for d, s, t in series if "0401" <= d[4:] <= "0930" and s is not None]
    downs = ups = 0
    first = None
    for (d0, a), (d1, b) in zip(season, season[1:]):
        if a >= TRIG > b:
            downs += 1
            if first is None:
                first = d1[4:6]
        if a < TRIG <= b:
            ups += 1
    down_cross[min(downs, 6)] += 1
    up_cross[min(ups, 6)] += 1
    first_down[first or "none"] += 1
    vals = [(d, s) for d, s, t in series if s is not None]
    for i in range(len(vals) - 7):
        d, a = vals[i]
        b = vals[i + 7][1]
        m = d[4:6]
        tot7[m] += 1
        if (a < TRIG) != (b < TRIG):
            flip7[m] += 1
        if "0601" <= d[4:] <= "0831" and a < TRIG:
            dry_days += 1
            if max(v for _, v in vals[i + 1:i + 8]) >= TRIG:
                refill7 += 1
    for d, s, t in series:
        if t is None or not ("0315" <= d[4:] <= "0515"):
            continue
        for th in frost:
            if t < th:
                frost[th][d] += 1

with gzip.open(path, "rt", encoding="utf-8", errors="replace", newline="") as f:
    reader = csv.reader(f, delimiter=";")
    header = [h.strip() for h in next(reader)]
    ix, iy, idate, iswi, itmin = (header.index(c) for c in ("LAMBX", "LAMBY", "DATE", "SWI", "TINF_H"))
    cur, series = None, []
    for r in reader:
        key = (r[ix], r[iy])
        if key != cur:
            flush(series)
            cur, series = key, []
        def num(v):
            try:
                return float(v)
            except ValueError:
                return None
        series.append((r[idate], num(r[iswi]), num(r[itmin])))
    flush(series)

def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))]

n = len(summer_share)
print("cells:", cells)
print("share of Jun-Aug days with SWI <", TRIG, "per cell, q05/q25/q50/q75/q95:", [round(q(summer_share, p), 2) for p in (0.05, 0.25, 0.5, 0.75, 0.95)])
print("  cells below trigger all summer (>=0.98):", round(sum(1 for s in summer_share if s >= 0.98) / n, 3), "| never (<=0.02):", round(sum(1 for s in summer_share if s <= 0.02) / n, 3))
print("downward crossings Apr-Sep per cell (6 = 6+):", dict(sorted(down_cross.items())))
print("upward crossings Apr-Sep per cell (6 = 6+):", dict(sorted(up_cross.items())))
print("month of first downward crossing:", dict(sorted(first_down.items())))
print("share of days whose side of the trigger differs 7 days later, by month:", {m: round(flip7[m] / tot7[m], 3) for m in sorted(tot7)})
print("summer dry cell-days:", dry_days, "| of which back above trigger within 7 days:", refill7, "=", round(refill7 / max(1, dry_days), 4))
for th, c in frost.items():
    print("frost dates 15 Mar-15 May, cells with TINF_H <", th, "top 8:", c.most_common(8))

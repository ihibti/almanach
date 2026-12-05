import csv, gzip, sys, math, collections

path = sys.argv[1]
want = ["LAMBX", "LAMBY", "DATE", "SWI", "WG_RACINE", "TINF_H", "TSUP_H", "PRELIQ", "ETP", "HU", "T"]

def norm(name):
    name = name.strip()
    return name[:-2] if name.endswith("_Q") else name

rows = 0
cells = {}
dates = collections.Counter()
hu_min, hu_max = math.inf, -math.inf
last = {}
with gzip.open(path, "rt", encoding="utf-8", errors="replace", newline="") as f:
    reader = csv.reader(f, delimiter=";")
    header = next(reader)
    names = [norm(h) for h in header]
    idx = {w: names.index(w) for w in want if w in names}
    print("columns:", len(header), "| raw header:", ";".join(header))
    print("missing wanted:", [w for w in want if w not in idx])
    for r in reader:
        rows += 1
        key = (r[idx["LAMBX"]], r[idx["LAMBY"]])
        d = r[idx["DATE"]]
        dates[d] += 1
        def num(col):
            v = r[idx[col]].strip() if col in idx else ""
            try:
                return float(v)
            except ValueError:
                return None
        swi, wg, tmin, hu = num("SWI"), num("WG_RACINE"), num("TINF_H"), num("HU")
        if hu is not None:
            hu_min, hu_max = min(hu_min, hu), max(hu_max, hu)
        acc = cells.setdefault(key, [0, 0.0, 0.0, 0.0, 0.0, 0.0])
        if swi is not None and wg is not None:
            acc[0] += 1; acc[1] += wg; acc[2] += swi; acc[3] += wg * wg; acc[4] += swi * swi; acc[5] += wg * swi
        last[key] = (d, swi, tmin, num("PRELIQ"), num("ETP"))

ds = sorted(dates)
print("rows:", rows, "| cells:", len(cells), "| dates:", ds[0], "to", ds[-1], "| n dates:", len(ds))
print("HU min/max:", hu_min, hu_max)

r2s, wilts, fcs = [], [], []
for n, sx, sy, sxx, syy, sxy in cells.values():
    if n < 10:
        continue
    vx = sxx - sx * sx / n
    vy = syy - sy * sy / n
    if vx <= 1e-9 or vy <= 1e-9:
        continue
    cov = sxy - sx * sy / n
    slope = cov / vx
    intercept = (sy - slope * sx) / n
    r2s.append(cov * cov / (vx * vy))
    if slope > 0:
        wilts.append(-intercept / slope)
        fcs.append((1 - intercept) / slope)

def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None

print("SWI ~ WG_RACINE per cell: n fits", len(r2s), "| R2 q05/q50/q95:", [round(q(r2s, p), 4) for p in (0.05, 0.5, 0.95)], "| share R2>0.99:", round(sum(1 for x in r2s if x > 0.99) / max(1, len(r2s)), 3))
print("implied wilting point q05/q50/q95:", [round(q(wilts, p), 3) for p in (0.05, 0.5, 0.95)])
print("implied field capacity q05/q50/q95:", [round(q(fcs, p), 3) for p in (0.05, 0.5, 0.95)])

latest = ds[-1]
swis = [v[1] for v in last.values() if v[0] == latest and v[1] is not None]
tmins = [v[2] for v in last.values() if v[0] == latest and v[2] is not None]
print("latest date", latest, "| SWI q05/q25/q50/q75/q95:", [round(q(swis, p), 3) for p in (0.05, 0.25, 0.5, 0.75, 0.95)], "| max:", round(max(swis), 3))
for th in (0.85, 0.92, 0.95, 1.0):
    print("  share of cells with SWI >", th, ":", round(sum(1 for s in swis if s > th) / len(swis), 3))
print("  TINF_H q05/q50/q95:", [round(q(tmins, p), 1) for p in (0.05, 0.5, 0.95)], "| share < 0:", round(sum(1 for t in tmins if t < 0) / len(tmins), 3), "| share < -2:", round(sum(1 for t in tmins if t < -2) / len(tmins), 3))

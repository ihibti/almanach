import sys, csv, collections, glob
from datetime import date
import numpy as np
import openpyxl

xlsx, work = sys.argv[1:3]
wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
rows = list(wb["Données régions"].iter_rows(values_only=True))
body = [r for r in rows[6:] if r and len(r) > 10 and r[1]]
print("cultures:", collections.Counter(str(r[1]) for r in body).most_common())
cer_regions = sorted({str(r[2]) for r in body})
weeks_all = sorted({str(r[3]) for r in body})
print("weeks:", weeks_all[0], "..", weeks_all[-1])

def num(v):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None

sow = {}
for r in body:
    if str(r[1]).strip() == "Blé tendre":
        v = num(r[4])
        if v is not None:
            sow[(str(r[2]).strip(), str(r[3]).strip())] = v

reg_day = collections.defaultdict(dict)
for path in sorted(glob.glob(f"{work}/y*_region.csv")):
    for r in csv.DictReader(open(path, encoding="utf-8")):
        reg_day[r["region"]][r["date"]] = (float(r["mean_swi"]), float(r["share_lt_080"]), float(r["share_lt_070"]), float(r["mean_rain"]))
sim_regions = sorted(reg_day)
print("regions only in Céré'Obs:", [x for x in cer_regions if x not in sim_regions])
print("regions matched:", [x for x in cer_regions if x in sim_regions])

wk = collections.defaultdict(list)
for reg, byd in reg_day.items():
    for d, vals in byd.items():
        iso = date(int(d[:4]), int(d[4:6]), int(d[6:])).isocalendar()
        wk[(reg, f"{iso[0]}-S{iso[1]:02d}")].append(vals)

recs = []
for (reg, w), cur in sow.items():
    y, n = int(w[:4]), int(w[6:])
    if y < 2023 or n < 36:
        continue
    prev = sow.get((reg, f"{y}-S{n - 1:02d}"))
    days = wk.get((reg, w))
    if prev is None or not days or len(days) < 5:
        continue
    if not (2 <= prev <= 92):
        continue
    a = np.array(days)
    recs.append((reg, w, prev, cur - prev, (cur - prev) / (100 - prev), a[:, 0].mean(), a[:, 1].mean(), a[:, 2].mean(), a[:, 3].mean()))
print("active sowing region-weeks:", len(recs), "| seasons:", sorted({r[1][:4] for r in recs}))

def spearman(x, y):
    rx = np.argsort(np.argsort(x)).astype(float); ry = np.argsort(np.argsort(y)).astype(float)
    return float(np.corrcoef(rx, ry)[0, 1])

rel = np.array([r[4] for r in recs]); dlt = np.array([r[3] for r in recs])
for name, col in (("mean SWI", 5), ("share of cells with SWI < 0.8", 6), ("share of cells with SWI < 0.7", 7), ("mean daily rain, mm", 8)):
    x = np.array([r[col] for r in recs])
    lo, hi = np.quantile(x, [1 / 3, 2 / 3])
    print(f"{name}: Spearman with weekly sowing progress (share of remaining area) {spearman(x, rel):+.2f} | progress in bottom tercile {rel[x <= lo].mean():.2f}, middle {rel[(x > lo) & (x < hi)].mean():.2f}, top {rel[x >= hi].mean():.2f}")
within = []
for reg in sorted({r[0] for r in recs}):
    m = [r for r in recs if r[0] == reg]
    if len(m) >= 8:
        within.append(spearman(np.array([r[6] for r in m]), np.array([r[4] for r in m])))
print("within-region Spearman (share SWI < 0.8 vs progress): median", round(float(np.median(within)), 2), "| regions positive:", sum(1 for v in within if v > 0), "of", len(within))
by_season = collections.defaultdict(list)
for r in recs:
    by_season[r[1][:4]].append(r)
for s, m in sorted(by_season.items()):
    print(f"season {s}: n={len(m)} mean SWI {np.mean([r[5] for r in m]):.2f} | mean weekly progress {np.mean([r[4] for r in m]):.2f} | mean rain {np.mean([r[8] for r in m]):.1f} mm/day")

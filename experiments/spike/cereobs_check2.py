import sys, csv, collections, glob
from datetime import date, timedelta
import numpy as np
import openpyxl

xlsx, work = sys.argv[1:3]
ALIAS = {"Grand-Est": "Grand Est", "Ile-de-France": "Île-de-France", "Pays-de-la-Loire": "Pays de la Loire"}
wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
rows = list(wb["Données régions"].iter_rows(values_only=True))
sow = {}
for r in rows[6:]:
    if r and len(r) > 10 and r[1] and str(r[1]).strip() == "Blé tendre":
        try:
            sow[(ALIAS.get(str(r[2]).strip(), str(r[2]).strip()), str(r[3]).strip())] = float(str(r[4]).replace(",", "."))
        except (TypeError, ValueError):
            pass
reg_day = collections.defaultdict(dict)
for path in sorted(glob.glob(f"{work}/y*_region.csv")):
    for r in csv.DictReader(open(path, encoding="utf-8")):
        reg_day[r["region"]][r["date"]] = (float(r["mean_swi"]), float(r["mean_rain"]))

def week_days(y, n):
    mon = date.fromisocalendar(y, n, 1)
    return [(mon + timedelta(days=i)).strftime("%Y%m%d") for i in range(7)]

recs = []
for (reg, w), cur in sow.items():
    y, n = int(w[:4]), int(w[6:])
    if y < 2023 or n < 37:
        continue
    prev = sow.get((reg, f"{y}-S{n - 1:02d}"))
    if prev is None or not (2 <= prev <= 92):
        continue
    for shift, label in ((0, "same ISO week"), (-1, "week before")):
        days = [reg_day[reg].get(d) for d in week_days(y, n + shift)]
        if any(v is None for v in days):
            continue
        rain = np.array([v[1] for v in days]); swi = np.array([v[0] for v in days])
        prior = [reg_day[reg].get(d) for d in week_days(y, n + shift - 1)]
        workable = 0
        allr = ([v[1] for v in prior] if all(prior) else [0.0] * 7) + list(rain)
        for i in range(7, 14):
            if allr[i] < 1.0 and allr[i - 1] < 3.0 and sum(allr[i - 2:i + 1]) < 8.0:
                workable += 1
        recs.append((label, reg, w, (cur - prev) / (100 - prev), rain.mean(), int((rain < 1.0).sum()), workable, swi.mean()))

def spearman(x, y):
    rx = np.argsort(np.argsort(x)).astype(float); ry = np.argsort(np.argsort(y)).astype(float)
    return float(np.corrcoef(rx, ry)[0, 1])

for label in ("same ISO week", "week before"):
    m = [r for r in recs if r[0] == label]
    rel = np.array([r[3] for r in m])
    print(f"[{label}] region-weeks {len(m)}, regions {len({r[1] for r in m})}")
    for name, col in (("mean rain", 4), ("dry days (regional mean rain < 1 mm)", 5), ("workable days (dry today, < 3 mm yesterday, < 8 mm over 3 days)", 6), ("mean SWI", 7)):
        x = np.array([float(r[col]) for r in m])
        print(f"   {name}: Spearman {spearman(x, rel):+.2f}")
    wd = np.array([r[6] for r in m])
    for lo, hi in ((0, 1), (2, 3), (4, 5), (6, 7)):
        sel = (wd >= lo) & (wd <= hi)
        if sel.sum():
            print(f"   {lo}-{hi} workable days: n={int(sel.sum())}, mean share of remaining area sown that week {rel[sel].mean():.2f}")

import csv, gzip, sys
import numpy as np

path, cells_csv, sample_csv, out_prefix = sys.argv[1:5]
VARS = ["SWI", "TINF_H", "T", "PRELIQ", "ETP", "WG_RACINE", "TSUP_H", "HU"]
region = {}
with open(cells_csv, newline="", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        if r["region"]:
            region[(r["lambx"], r["lamby"])] = r["region"]
sample = {}
with open(sample_csv, newline="", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        sample[(r["lambx"], r["lamby"])] = int(r["idx"])

agg = {}
samp = {}
with gzip.open(path, "rt", newline="") as f:
    rd = csv.reader(f, delimiter=";")
    h = [c.strip() for c in next(rd)]
    iv = [h.index(v) for v in VARS]
    idate = h.index("DATE")
    for r in rd:
        key = (r[0].strip(), r[1].strip())
        reg = region.get(key)
        if reg is None:
            continue
        d = r[idate]
        try:
            swi = float(r[iv[0]]); tmin = float(r[iv[1]]); rain = float(r[iv[3]])
        except ValueError:
            continue
        a = agg.get((reg, d))
        if a is None:
            a = agg[(reg, d)] = [0, 0.0, 0, 0, 0, 0, 0.0, 0]
        a[0] += 1; a[1] += swi
        a[2] += swi < 0.6; a[3] += swi < 0.7; a[4] += swi < 0.8; a[5] += swi < 0.9
        a[6] += rain; a[7] += tmin < -2.8
        si = sample.get(key)
        if si is not None:
            vals = []
            for i in iv:
                try:
                    vals.append(float(r[i]))
                except ValueError:
                    vals.append(float("nan"))
            samp.setdefault(si, {})[d] = vals

dates = sorted({d for (_, d) in agg})
di = {d: i for i, d in enumerate(dates)}
arr = np.full((300, len(dates), len(VARS)), np.nan, dtype=np.float32)
for si, byd in samp.items():
    for d, vals in byd.items():
        arr[si, di[d]] = vals
np.savez_compressed(out_prefix + "_sample.npz", dates=np.array(dates), data=arr, vars=np.array(VARS))
with open(out_prefix + "_region.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["region", "date", "n", "mean_swi", "share_lt_060", "share_lt_070", "share_lt_080", "share_lt_090", "mean_rain", "share_tmin_lt_m28"])
    for (reg, d), a in sorted(agg.items()):
        n = a[0]
        w.writerow([reg, d, n, round(a[1] / n, 4), round(a[2] / n, 4), round(a[3] / n, 4), round(a[4] / n, 4), round(a[5] / n, 4), round(a[6] / n, 3), round(a[7] / n, 4)])
print(out_prefix, "dates", dates[0], dates[-1], len(dates), "sample cells with data", len(samp))

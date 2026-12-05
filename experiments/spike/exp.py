import sys, time, json
import numpy as np, torch
from timestral import TimestralForecaster

work, models, size, which = sys.argv[1:5]
CTX = 730

parts = [np.load(f"{work}/y{t}_sample.npz", allow_pickle=False) for t in ("2023", "2024", "2025", "2026", "latest")]
VARS = [str(v) for v in parts[0]["vars"]]
bydate = {}
for p in parts:
    for j, d in enumerate(p["dates"]):
        bydate[str(d)] = p["data"][:, j, :]
dates = sorted(bydate)
data = np.stack([bydate[d] for d in dates], axis=1)
from datetime import date, timedelta
d0 = date(int(dates[0][:4]), int(dates[0][4:6]), int(dates[0][6:]))
assert all(dates[i] == (d0 + timedelta(days=i)).strftime("%Y%m%d") for i in range(len(dates))), "gap in dates"
di = {d: i for i, d in enumerate(dates)}
print(f"data {data.shape} {dates[0]}..{dates[-1]} nan share {np.isnan(data).mean():.5f}", flush=True)

f = TimestralForecaster.from_pretrained(f"{models}/Timestral-{size}", device="cpu")
LV = np.array(f.quantile_levels)
I10, I50, I90 = [list(f.quantile_levels).index(x) for x in (0.1, 0.5, 0.9)]

def cutoffs(start, end, step):
    out, d = [], date(int(start[:4]), int(start[4:6]), int(start[6:]))
    e = date(int(end[:4]), int(end[4:6]), int(end[6:]))
    while d <= e:
        out.append(di[d.strftime("%Y%m%d")])
        d += timedelta(days=step)
    return out

def run(var, cuts, H):
    v = VARS.index(var)
    s = data[:, :, v]
    ctx = np.stack([s[c, i - CTX + 1:i + 1] for i in cuts for c in range(s.shape[0])])
    t0 = time.time()
    qs = []
    for b in range(0, len(ctx), 512):
        qs.append(f.forecast(ctx[b:b + 512], prediction_length=H).quantiles[:, 0].numpy())
    q = np.concatenate(qs)
    dt = time.time() - t0
    ii = np.array([i for i in cuts for _ in range(s.shape[0])])
    cc = np.array([c for _ in cuts for c in range(s.shape[0])])
    y = np.stack([s[cc, ii + k] for k in range(1, H + 1)], axis=1)
    pers = np.repeat(s[cc, ii][:, None], H, axis=1)
    seas = np.stack([s[cc, ii + k - 365] for k in range(1, H + 1)], axis=1)
    clim = np.stack([np.mean([s[cc, ii + k - 365 * yy + o] for yy in (1, 2) for o in range(-7, 8)], axis=0) for k in range(1, H + 1)], axis=1)
    print(f"\n=== {var} | {len(cuts)} cutoffs x {s.shape[0]} cells = {len(ctx)} series | horizon {H} | Timestral-{size} {dt:.0f}s = {len(ctx)/dt:.0f} series/s", flush=True)
    return q, y, pers, seas, clim, s[cc, ii]

def series_metrics(q, y, pers, seas, clim, leads):
    print("lead | MAE model | persistence | same-day-last-year | 2y climatology | ratio vs best baseline | q10-q90 coverage | quantile loss")
    for k in leads:
        yk = y[:, k - 1]
        mm = np.abs(q[:, k - 1, I50] - yk).mean()
        mp, ms, mc = (np.abs(b[:, k - 1] - yk).mean() for b in (pers, seas, clim))
        cov = ((yk >= q[:, k - 1, I10]) & (yk <= q[:, k - 1, I90])).mean()
        pin = np.mean([np.maximum(l * (yk - q[:, k - 1, j]), (l - 1) * (yk - q[:, k - 1, j])).mean() for j, l in enumerate(LV)])
        print(f"{k:>4} | {mm:.3f} | {mp:.3f} | {ms:.3f} | {mc:.3f} | {mm / min(mp, ms, mc):.2f} | {cov:.2f} | {pin:.4f}")

def prob_below(qk, thr):
    eps = np.arange(qk.shape[1]) * 1e-7
    return np.array([np.interp(thr, row + eps, LV, left=0.005, right=0.995) for row in qk])

def rev(p, ev, r, ref_policy=None):
    s = ev.mean()
    act = p > r
    e_model = (act * r + (~act) * ev).mean()
    e_clim = min(r, s)
    e_perf = s * r
    return (e_clim - e_model) / (e_clim - e_perf) if e_clim > e_perf else float("nan")

def event_metrics(name, p, ev, p_pers, ratios):
    n, s = len(ev), ev.mean()
    if n == 0 or s in (0.0, 1.0):
        print(f"  {name}: n={n} events={int(ev.sum())} -> no contrast"); return
    bs = ((p - ev) ** 2).mean()
    bs_base = ((s - ev) ** 2).mean()
    bs_pers = ((p_pers - ev) ** 2).mean()
    line = f"  {name}: n={n} events={int(ev.sum())} base rate={s:.3f} | Brier model {bs:.4f}, base rate {bs_base:.4f}, persistence {bs_pers:.4f} | skill vs base rate {1 - bs / bs_base:+.2f}, vs persistence {1 - bs / bs_pers if bs_pers > 0 else float('nan'):+.2f}"
    for r in ratios:
        line += f" | value@{r}: model {rev(p, ev, r):+.2f}, persistence {rev(p_pers.astype(float), ev, r):+.2f}, undecided {np.mean(np.abs(p - r) < 0.15):.2f}"
    print(line, flush=True)

if which in ("frost", "all"):
    q, y, pers, seas, clim, last = run("TINF_H", cutoffs("20250310", "20250424", 1), 7)
    series_metrics(q, y, pers, seas, clim, (1, 2, 3, 5, 7))
    for thr in (-2.8, 0.0):
        for k in (1, 2, 3, 5):
            ev = y[:, k - 1] < thr
            event_metrics(f"frost below {thr} C at lead {k}", prob_below(q[:, k - 1], thr), ev, (last < thr).astype(float), (0.16, 0.3))

if which in ("irrig", "all"):
    q, y, pers, seas, clim, last = run("SWI", cutoffs("20250501", "20250630", 2), 14)
    series_metrics(q, y, pers, seas, clim, (1, 3, 7, 14))
    for k in (3, 7, 14):
        ev = y[:, k - 1] < 0.45
        p = prob_below(q[:, k - 1], 0.45)
        event_metrics(f"SWI below 0.45 at lead {k}, all cases", p, ev, (last < 0.45).astype(float), (0.16,))
        m = last >= 0.45
        event_metrics(f"SWI below 0.45 at lead {k}, plots not yet at the trigger (onset)", p[m], ev[m], np.zeros(m.sum()), (0.16,))

if which in ("field", "all"):
    cuts = cutoffs("20241001", "20241127", 2) + cutoffs("20251001", "20251127", 2) + cutoffs("20261001", "20261127", 2)
    q, y, pers, seas, clim, last = run("SWI", cuts, 7)
    series_metrics(q, y, pers, seas, clim, (1, 3, 5, 7))
    for thr in (0.8,):
        for k in (3, 7):
            ev = y[:, k - 1] > thr
            p = 1 - prob_below(q[:, k - 1], thr)
            event_metrics(f"SWI above {thr} (too wet) at lead {k}, all cases", p, ev, (last > thr).astype(float), (0.3, 0.5))
            m = last <= thr
            event_metrics(f"  workable now, closes by lead {k}", p[m], ev[m], np.zeros(m.sum()), (0.3, 0.5))
            m = last > thr
            event_metrics(f"  too wet now, opens by lead {k}", 1 - p[m], ~ev[m], np.zeros(m.sum()), (0.3, 0.5))
print("done", flush=True)

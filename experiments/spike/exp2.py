import sys, time
import numpy as np
from datetime import date, timedelta, datetime
from timestral import TimestralForecaster

work, models, which = sys.argv[1:4]
CTX = 730
parts = [np.load(f"{work}/y{t}_sample.npz", allow_pickle=False) for t in ("2023", "2024", "2025", "2026", "latest")]
VARS = [str(v) for v in parts[0]["vars"]]
bydate = {}
for p in parts:
    for j, d in enumerate(p["dates"]):
        bydate[str(d)] = p["data"][:, j, :]
dates = sorted(bydate)
data = np.stack([bydate[d] for d in dates], axis=1)
di = {d: i for i, d in enumerate(dates)}
ND = len(dates)
_models = {}

def model(size):
    if size not in _models:
        _models[size] = TimestralForecaster.from_pretrained(f"{models}/Timestral-{size}", device="cpu")
    return _models[size]

LV = np.array(model("28M").quantile_levels)
I10, I50, I90 = [list(LV).index(x) for x in (0.1, 0.5, 0.9)]

def cutoffs(start, end, step):
    out, d = [], date(int(start[:4]), int(start[4:6]), int(start[6:]))
    e = date(int(end[:4]), int(end[4:6]), int(end[6:]))
    while d <= e:
        out.append(di[d.strftime("%Y%m%d")])
        d += timedelta(days=step)
    return out

def window(s, c, i):
    lo = i - CTX + 1
    w = s[c, max(lo, 0):i + 1]
    return w if lo >= 0 else np.concatenate([np.full(-lo, np.nan, dtype=np.float32), w])

def forecast(size, ctx, H, known=None, past=None):
    f, qs, t0 = model(size), [], time.time()
    for b in range(0, len(ctx), 512):
        kw = {}
        if known is not None:
            kw["known_covariates"] = known[b:b + 512]
        if past is not None:
            kw["past_covariates"] = past[b:b + 512]
        qs.append(f.forecast(ctx[b:b + 512], prediction_length=H, **kw).quantiles[:, 0].numpy())
    return np.concatenate(qs), len(ctx) / (time.time() - t0)

def prob_below(qk, thr):
    eps = np.arange(qk.shape[1]) * 1e-7
    return np.array([np.interp(thr, row + eps, LV, left=0.005, right=0.995) for row in qk])

def rev(p, ev, r):
    s = ev.mean(); act = p > r
    e_model = (act * r + (~act) * ev).mean(); e_clim = min(r, s); e_perf = s * r
    return (e_clim - e_model) / (e_clim - e_perf) if e_clim > e_perf else float("nan")

def brier_line(name, ev, probs, ratio):
    s = ev.mean(); base = ((s - ev) ** 2).mean()
    out = f"  {name}: n={len(ev)} events={int(ev.sum())} base rate {s:.3f}"
    for label, p in probs:
        bs = ((p - ev) ** 2).mean()
        out += f" | {label}: Brier skill {1 - bs / base:+.2f}, value@{ratio} {rev(p, ev, ratio):+.2f}"
    print(out, flush=True)

def nwp_daily(path, agg, hour0, end_label):
    z = np.load(path, allow_pickle=False)
    times = [datetime.fromisoformat(str(t)) for t in z["times"]]
    arr = z["data"]
    lab = [((t + timedelta(hours=24 - hour0)) if end_label else (t - timedelta(hours=hour0))).strftime("%Y%m%d") for t in times]
    out = np.full((arr.shape[0], ND, 8), np.nan, dtype=np.float32)
    lab = np.array(lab)
    for d in sorted(set(lab)):
        if d not in di:
            continue
        m = lab == d
        if m.sum() != 24:
            continue
        blk = arr[:, :, m]
        ok = np.isfinite(blk).sum(-1) >= 22
        with np.errstate(all="ignore"):
            val = np.nanmin(blk, -1) if agg == "min" else np.nansum(blk, -1)
        out[:, di[d], :] = np.where(ok, val, np.nan)
    return out, [int(i) for i in z["idx"]]

def best_convention(path, agg, hour0, var):
    best = None
    for end_label in (True, False):
        nd, idx = nwp_daily(path, agg, hour0, end_label)
        truth = data[idx][:, :, VARS.index(var)]
        m = np.isfinite(nd[:, :, 0])
        r = np.corrcoef(nd[:, :, 0][m], truth[m])[0, 1]
        print(f"  alignment {var}: window {'ending' if end_label else 'starting'} at {hour0:02d} UTC on the labelled date -> corr with SIM2 {r:.3f}, bias {np.mean(nd[:, :, 0][m] - truth[m]):+.2f}")
        if best is None or r > best[0]:
            best = (r, nd, idx)
    return best[1], best[2]

def cases(idx, cuts):
    return np.array([c for i in cuts for c in range(len(idx))]), np.array([i for i in cuts for _ in idx])

if which in ("frost", "all"):
    print("\n=== FROST: Timestral against the archived ECMWF forecast, 60 cells, 10 Mar - 24 Apr 2025", flush=True)
    nd, idx = best_convention(f"{work}/nwp_t2m_frost.npz", "min", 18, "TINF_H")
    s = data[idx][:, :, VARS.index("TINF_H")]
    cuts = cutoffs("20250310", "20250424", 1); H = 7
    cc, ii = cases(idx, cuts)
    ctx = np.stack([window(s, c, i) for c, i in zip(cc, ii)])
    y = np.stack([s[cc, ii + k] for k in range(1, H + 1)], 1)
    raw = np.stack([nd[cc, ii + k, k] for k in range(1, H + 1)], 1)
    bias = np.stack([np.nanmean(np.stack([s[cc, ii - j] - nd[cc, ii - j, k] for j in range(0, 30)], 0), 0) for k in range(1, H + 1)], 1)
    bc = raw + bias
    known = np.stack([np.concatenate([window(nd[:, :, 1], c, i), [nd[c, i + k, k] for k in range(1, H + 1)]]) for c, i in zip(cc, ii)])[:, None, :].astype(np.float32)
    q0, _ = forecast("28M", ctx, H)
    q1, sp = forecast("28M", ctx, H, known=known)
    print(f"  {len(ctx)} series, with covariate {sp:.0f} series/s; covariate missing in horizon: {np.isnan(raw).mean():.3f}")
    print("lead | Timestral history | Timestral + forecast covariate | raw ECMWF | ECMWF bias-corrected (30 d) | persistence | coverage q10-q90 (+cov)")
    for k in (1, 2, 3, 5, 7):
        yk = y[:, k - 1]; m = np.isfinite(raw[:, k - 1])
        print(f"{k:>4} | {np.abs(q0[m, k - 1, I50] - yk[m]).mean():.2f} | {np.abs(q1[m, k - 1, I50] - yk[m]).mean():.2f} | {np.abs(raw[m, k - 1] - yk[m]).mean():.2f} | {np.abs(bc[m, k - 1] - yk[m]).mean():.2f} | {np.abs(s[cc, ii][m] - yk[m]).mean():.2f} | {((yk[m] >= q1[m, k - 1, I10]) & (yk[m] <= q1[m, k - 1, I90])).mean():.2f}")
    for thr in (-2.8, 0.0):
        for k in (1, 3, 5):
            m = np.isfinite(bc[:, k - 1]); ev = y[m, k - 1] < thr
            if ev.sum() == 0:
                print(f"  below {thr} at lead {k}: no events"); continue
            brier_line(f"below {thr} C at lead {k}", ev, [("Timestral history", prob_below(q0[m, k - 1], thr)), ("Timestral + covariate", prob_below(q1[m, k - 1], thr)), ("raw ECMWF yes/no", (raw[m, k - 1] < thr).astype(float)), ("bias-corrected ECMWF yes/no", (bc[m, k - 1] < thr).astype(float))], 0.3)

if which in ("irrigcov", "all"):
    print("\n=== IRRIGATION ONSET: what the rain forecast adds, 60 cells, May - June 2025", flush=True)
    nd, idx = best_convention(f"{work}/nwp_precip_2025.npz", "sum", 6, "PRELIQ")
    s = data[idx][:, :, VARS.index("SWI")]
    rain = data[idx][:, :, VARS.index("PRELIQ")]; etp = data[idx][:, :, VARS.index("ETP")]
    cuts = cutoffs("20250501", "20250630", 2); H = 7
    cc, ii = cases(idx, cuts)
    ctx = np.stack([window(s, c, i) for c, i in zip(cc, ii)])
    y = np.stack([s[cc, ii + k] for k in range(1, H + 1)], 1)
    last = s[cc, ii]
    known = np.stack([np.concatenate([window(nd[:, :, 1], c, i), [nd[c, i + k, k] for k in range(1, H + 1)]]) for c, i in zip(cc, ii)])[:, None, :].astype(np.float32)
    past = np.stack([np.stack([window(rain, c, i), window(etp, c, i)]) for c, i in zip(cc, ii)]).astype(np.float32)
    both_known = np.stack([np.concatenate([window(rain, c, i), [nd[c, i + k, k] for k in range(1, H + 1)]]) for c, i in zip(cc, ii)])[:, None, :].astype(np.float32)
    variants = [("history only", forecast("28M", ctx, H)[0]), ("+ observed rain and ETP (past)", forecast("28M", ctx, H, past=past)[0]), ("+ rain forecast (known)", forecast("28M", ctx, H, known=known)[0]), ("+ observed rain then rain forecast (known)", forecast("28M", ctx, H, known=both_known)[0]), ("+ past rain/ETP + rain forecast", forecast("28M", ctx, H, known=both_known, past=past[:, 1:2])[0])]
    print(f"  {len(ctx)} series")
    print("variant | MAE lead 3 | lead 7 | coverage lead 7 | onset lead 7: Brier skill, value@0.16")
    pers3, pers7 = np.abs(last - y[:, 2]).mean(), np.abs(last - y[:, 6]).mean()
    print(f"  persistence | {pers3:.4f} | {pers7:.4f}")
    m = last >= 0.45; ev = y[m, 6] < 0.45; base = ((ev.mean() - ev) ** 2).mean()
    for name, q in variants:
        p = prob_below(q[m, 6], 0.45)
        print(f"  {name} | {np.abs(q[:, 2, I50] - y[:, 2]).mean():.4f} | {np.abs(q[:, 6, I50] - y[:, 6]).mean():.4f} | {((y[:, 6] >= q[:, 6, I10]) & (y[:, 6] <= q[:, 6, I90])).mean():.2f} | {1 - ((p - ev) ** 2).mean() / base:+.2f}, {rev(p, ev, 0.16):+.2f}", flush=True)
    print(f"  onset cases at lead 7: n={int(m.sum())}, events={int(ev.sum())}")

if which in ("sizes", "all"):
    print("\n=== IRRIGATION ONSET: second season (May - June 2026) and model sizes, 300 cells, history only", flush=True)
    s = data[:, :, VARS.index("SWI")]
    idx = list(range(s.shape[0])); H = 14
    for size, step in (("5M", 2), ("28M", 2), ("123M", 6), ("209M", 6)):
        cuts = cutoffs("20260501", "20260630", step)
        cc, ii = cases(idx, cuts)
        ctx = np.stack([window(s, c, i) for c, i in zip(cc, ii)])
        y = np.stack([s[cc, ii + k] for k in range(1, H + 1)], 1); last = s[cc, ii]
        q, sp = forecast(size, ctx, H)
        m = last >= 0.45
        line = f"  Timestral-{size}: {len(ctx)} series at {sp:.0f}/s | MAE lead 7 {np.abs(q[:, 6, I50] - y[:, 6]).mean():.4f} (persistence {np.abs(last - y[:, 6]).mean():.4f}), lead 14 {np.abs(q[:, 13, I50] - y[:, 13]).mean():.4f} (persistence {np.abs(last - y[:, 13]).mean():.4f}) | coverage lead 7 {((y[:, 6] >= q[:, 6, I10]) & (y[:, 6] <= q[:, 6, I90])).mean():.2f}"
        for k in (7, 14):
            ev = y[m, k - 1] < 0.45; p = prob_below(q[m, k - 1], 0.45); base = ((ev.mean() - ev) ** 2).mean()
            line += f" | onset lead {k}: n={int(m.sum())} events={int(ev.sum())} Brier skill {1 - ((p - ev) ** 2).mean() / base:+.2f} value@0.16 {rev(p, ev, 0.16):+.2f} undecided {np.mean(np.abs(p - 0.16) < 0.15):.2f}"
        print(line, flush=True)

if which in ("field", "all"):
    print("\n=== FIELD WORK: rain-based workable days, 300 cells, Oct - Nov 2024/2025/2026, history only", flush=True)
    rain = data[:, :, VARS.index("PRELIQ")]
    w = np.zeros_like(rain)
    w[:, 2:] = ((rain[:, 2:] < 1.0) & (rain[:, 1:-1] < 3.0) & (rain[:, 2:] + rain[:, 1:-1] + rain[:, :-2] < 8.0)).astype(np.float32)
    idx = list(range(rain.shape[0])); H = 7
    cuts = cutoffs("20241001", "20241127", 4) + cutoffs("20251001", "20251127", 4) + cutoffs("20261001", "20261127", 4)
    cc, ii = cases(idx, cuts)
    ctx = np.stack([window(w, c, i) for c, i in zip(cc, ii)])
    y = np.stack([w[cc, ii + k] for k in range(1, H + 1)], 1); last = w[cc, ii]
    q, sp = forecast("28M", ctx, H)
    print(f"  {len(ctx)} series at {sp:.0f}/s | share of workable days {y.mean():.2f}")
    for k in (1, 3, 5):
        ev = y[:, k - 1] > 0.5
        brier_line(f"workable day at lead {k}", ev, [("Timestral history", 1 - prob_below(q[:, k - 1], 0.5)), ("persistence yes/no", last)], 0.5)
    total = y.sum(1); med = q[:, :, I50].sum(1)
    print(f"  workable days in the next 7: MAE of summed medians {np.abs(med - total).mean():.2f} | always the seasonal mean {np.abs(total.mean() - total).mean():.2f} | persistence x7 {np.abs(last * 7 - total).mean():.2f}")
print("done", flush=True)

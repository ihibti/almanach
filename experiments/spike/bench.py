import sys, time
import numpy as np, torch
from timestral import TimestralForecaster

root = sys.argv[1]
rng = np.random.default_rng(0)
ctx = rng.standard_normal((256, 1, 730)).cumsum(-1).astype(np.float32)
for size in ("5M", "28M", "123M", "209M"):
    for dev in ("cpu", "mps"):
        try:
            f = TimestralForecaster.from_pretrained(f"{root}/Timestral-{size}", device=dev)
            f.forecast(ctx[:8], prediction_length=14)
            t0 = time.time()
            out = f.forecast(ctx, prediction_length=14)
            q = out.quantiles
            if dev == "mps":
                torch.mps.synchronize()
            dt = time.time() - t0
            print(f"{size:>5} {dev}: 256 series x 730 ctx x 14 horizon in {dt:.2f}s = {256/dt:.0f} series/s | shape {tuple(q.shape)} | finite {bool(torch.isfinite(q).all())}", flush=True)
        except Exception as e:
            print(f"{size:>5} {dev}: FAILED {type(e).__name__}: {str(e)[:120]}", flush=True)

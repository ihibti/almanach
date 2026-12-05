import csv, json, sys, time, urllib.request, urllib.parse
import numpy as np
from datetime import datetime, timedelta

sample_csv, out, var, start, end, ncells = sys.argv[1:7]
ncells = int(ncells)
cells = list(csv.DictReader(open(sample_csv, encoding="utf-8")))[:ncells]
cols = [var] + [f"{var}_previous_day{k}" for k in range(1, 8)]
hourly = {}
times = None
for b in range(0, ncells, 20):
    chunk = cells[b:b + 20]
    qs = urllib.parse.urlencode({
        "latitude": ",".join(c["lat"] for c in chunk), "longitude": ",".join(c["lon"] for c in chunk),
        "start_date": start, "end_date": end, "hourly": ",".join(cols),
        "models": "ecmwf_ifs025", "timezone": "GMT",
    })
    req = urllib.request.Request("https://previous-runs-api.open-meteo.com/v1/forecast?" + qs, headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=120) as r:
        cost = r.headers.get("X-RateLimit-Cost"); left = r.headers.get("X-RateLimit-Remaining")
        js = json.load(r)
    js = js if isinstance(js, list) else [js]
    for c, j in zip(chunk, js):
        times = j["hourly"]["time"]
        hourly[int(c["idx"])] = np.array([[np.nan if v is None else v for v in j["hourly"][col]] for col in cols], dtype=np.float32)
    print(f"cells {b}-{b + len(chunk) - 1}: ok, cost header {cost}, remaining {left}", flush=True)
    time.sleep(1)
np.savez_compressed(out, times=np.array(times), cols=np.array(cols), idx=np.array(sorted(hourly)), data=np.stack([hourly[i] for i in sorted(hourly)]))
print("saved", out, "hours", len(times), times[0], times[-1])

"""Exporte les données de départ (seed/*.jsonl) en un seul JSON lu par le front.

    python3 front/scripts/export_seed.py

Aucune donnée n'est inventée ici : parcelles, mailles, prévisions Timestral 28M et valeurs SIM2 viennent du seed.
Les valeurs SIM2 des jours suivant la date rejouée servent uniquement à l'affichage « ce qui s'est passé ensuite ».
"""
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "seed"
OUT = ROOT / "front" / "src" / "data" / "seed.json"


def rows(name):
    with open(SEED / f"{name}.jsonl") as f:
        return [json.loads(line) for line in f]


farm = rows("farms")[0]
plots = sorted(rows("plots"), key=lambda p: p["plot_id"])
cells = rows("cells")
swi = {(r["cell_id"], r["date"]): r["swi"] for r in rows("sim2_daily")}

runs = {}
for r in rows("forecasts"):
    if r["model_size"] != "28M" or r["anchored_by"] != "":
        continue
    cell = runs.setdefault(r["cutoff"], {}).setdefault(str(r["cell_id"]), {"q": [None] * 14})
    cell["q"][r["lead_day"] - 1] = [round(v, 4) for v in r["quantiles"]]

for cutoff, by_cell in runs.items():
    day = date.fromisoformat(cutoff)
    for cell_id, cell in by_cell.items():
        cell["obs"] = swi[(int(cell_id), cutoff)]
        cell["actual"] = [swi.get((int(cell_id), (day + timedelta(days=k)).isoformat())) for k in range(1, 15)]

expect = {}
for d in rows("decisions"):
    e = expect.setdefault(d["cutoff"], {"action": d["action"], "probability": 0, "watered": {}})
    e["probability"] = max(e["probability"], d["probability"])
    if d["watered_on"]:
        e["watered"][d["plot_id"]] = d["watered_on"]

OUT.write_text(json.dumps({
    "farm": {"id": farm["farm_id"], "reel": farm["reel_ha_per_day"]},
    "cells": [{"id": str(c["cell_id"]), "lambx": c["lambx"], "lamby": c["lamby"], "wp": c["wilting_point"], "fc": c["field_capacity"]} for c in cells],
    "plots": [{"id": p["plot_id"], "cell": str(p["cell_id"]), "area": p["area_ha"]} for p in plots],
    "dates": sorted(runs),
    "runs": runs,
    "expect": expect,
}, separators=(",", ":")))
print(f"{OUT.relative_to(ROOT)} : {len(runs)} dates, {OUT.stat().st_size // 1024} Ko")

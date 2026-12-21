"""Tahap E: bangun halaman gabungan (replay perbandingan + grafik hasil eksperimen).

Prasyarat (sekali saja):
  python -m experiments.run_all
  python -m experiments.analyze        # menghasilkan results/summary.csv dan results/paired_diff.csv

Hasil:  web/dashboard.html  (mandiri, data tertanam, bisa dibuka dengan menyeret ke browser)

Contoh:
  python export_dashboard.py
  python export_dashboard.py --seed 3
"""
import argparse
import csv
import json
import math
import os
import random
from dataclasses import asdict

from sim.config import TASK_KINDS, SimConfig
from sim.engine import make_cooks, run
from sim.tasks import generate_tasks

HERE = os.path.dirname(os.path.abspath(__file__))
CHART_METRICS = ["on_time_rate", "mean_completion_time_pen", "util_std", "messages_per_task", "completion_rate"]
PAIR_METRICS = {"on_time_rate", "mean_completion_time_pen", "util_std", "completion_rate"}


def num(x):
    """String CSV -> float, NaN/kosong -> None (JSON tidak mengenal NaN)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def build_trace(cfg: SimConfig) -> dict:
    metrics, frames = run(cfg)
    arrivals = generate_tasks(cfg, random.Random(cfg.seed))
    tasks = {t.id: {"kind": t.kind, "duration": t.duration, "arrival": t.arrival, "deadline": t.deadline}
             for ts in arrivals.values() for t in ts}
    cooks = [{"id": c.id, "specialty": [k for k, v in c.skills.items() if v > 1.0]} for c in make_cooks(cfg)]
    label = f"cnp_{cfg.bid_mode}" + ("_fix" if cfg.fix_stale_bids else "") + ("_crash" if cfg.failure_prob > 0 else "")
    return {"label": label, "config": asdict(cfg), "kinds": TASK_KINDS, "tasks": tasks,
            "cooks": cooks, "frames": frames, "metrics": metrics}


def load_results(resdir: str) -> dict:
    summary_path = os.path.join(resdir, "summary.csv")
    paired_path = os.path.join(resdir, "paired_diff.csv")
    for p in (summary_path, paired_path):
        if not os.path.exists(p):
            raise SystemExit(f"File {p} belum ada. Jalankan dulu:\n"
                             "  python -m experiments.run_all\n  python -m experiments.analyze")
    with open(summary_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    scenarios: dict = {}
    for r in rows:
        s = scenarios.setdefault(r["scenario"], {"param": r["param"], "values": [], "methods": [], "cell": {}})
        if r["value"] not in s["values"]:
            s["values"].append(r["value"])
        if r["method"] not in s["methods"]:
            s["methods"].append(r["method"])
        s["cell"][(r["value"], r["method"])] = r
    out = {}
    for name, s in scenarios.items():
        data = {}
        for m in CHART_METRICS:
            data[m] = {}
            for meth in s["methods"]:
                mean = [num(s["cell"].get((v, meth), {}).get(f"{m}_mean")) for v in s["values"]]
                std = [num(s["cell"].get((v, meth), {}).get(f"{m}_std")) for v in s["values"]]
                data[m][meth] = {"mean": mean, "std": std}
        out[name] = {"param": s["param"], "values": s["values"], "methods": s["methods"], "data": data}
    with open(paired_path, newline="", encoding="utf-8") as f:
        pairs = [{"s": r["scenario"], "v": r["value"], "c": r["candidate"], "b": r["baseline"],
                  "m": r["metric"], "d": num(r["mean_diff"]), "lo": num(r["ci95_low"]), "hi": num(r["ci95_high"])}
                 for r in csv.DictReader(f) if r["metric"] in PAIR_METRICS]
    return {"scenarios": out, "pairs": pairs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=9)
    ap.add_argument("--crash-prob", type=float, default=0.03, help="peluang crash koki per tick untuk versi demo crash")
    ap.add_argument("--results", default=os.path.join(HERE, "results"))
    ap.add_argument("--outdir", default=os.path.join(HERE, "web"))
    args = ap.parse_args()

    results = load_results(args.results)
    base = SimConfig(n_cooks=4, n_ticks=30, drain_ticks=200, arrival_rate=0.8, heterogeneous=True,
                     method="cnp", bid_mode="basic", seed=args.seed, record_trace=True)
    traces = [build_trace(base), build_trace(SimConfig(**{**asdict(base), "fix_stale_bids": True}))]
    # versi tambahan khusus tab "Dapur animasi": koki bisa crash (untuk memperlihatkan efek crash dan realokasi)
    crash = build_trace(SimConfig(**{**asdict(base), "fix_stale_bids": True, "failure_prob": args.crash_prob}))
    n_crash = sum(1 for a, b in zip(crash["frames"], crash["frames"][1:])
                  for x, y in zip(a["cooks"], b["cooks"]) if x["status"] != "DOWN" and y["status"] == "DOWN")

    with open(os.path.join(args.outdir, "dashboard_template.html"), encoding="utf-8") as f:
        html = f.read().replace("__NAV__", "").replace("__H1__", "Simulasi CNP dapur restoran: replay dan hasil eksperimen").replace("__PAGE__", "all").replace("__DASH_JSON__", json.dumps({"traces": traces, "extra": [crash], "results": results},
                                                             ensure_ascii=False))
    out = os.path.join(args.outdir, "dashboard.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Versi demo crash: {n_crash} kejadian crash")
    print(f"Skenario: {', '.join(results['scenarios'])} | {len(results['pairs'])} baris selisih berpasangan")
    print(f"Tersimpan: {out}")


if __name__ == "__main__":
    main()

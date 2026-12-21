"""Tahap C: bangun halaman perbandingan dua versi CNP (tanpa vs dengan perbaikan bid basi).

Kedua versi memakai pesanan, koki, dan seed yang SAMA, lalu diputar serempak.

Hasil:  web/compare.html  (data tertanam, bisa dibuka dengan klik ganda / seret ke browser)

Contoh:
  python export_compare.py                  # seed 9, bid basic
  python export_compare.py --seed 7
  python export_compare.py --bid-mode multi
"""
import argparse
import json
import os
import random
from dataclasses import asdict

from sim.config import TASK_KINDS, SimConfig
from sim.engine import make_cooks, run
from sim.tasks import generate_tasks

HERE = os.path.dirname(os.path.abspath(__file__))


def build_trace(cfg: SimConfig) -> dict:
    metrics, frames = run(cfg)
    arrivals = generate_tasks(cfg, random.Random(cfg.seed))
    tasks = {t.id: {"kind": t.kind, "duration": t.duration, "arrival": t.arrival, "deadline": t.deadline}
             for ts in arrivals.values() for t in ts}
    cooks = [{"id": c.id, "specialty": [k for k, v in c.skills.items() if v > 1.0]} for c in make_cooks(cfg)]
    label = f"cnp_{cfg.bid_mode}" + ("_fix" if cfg.fix_stale_bids else "")
    return {"label": label, "config": asdict(cfg), "kinds": TASK_KINDS, "tasks": tasks,
            "cooks": cooks, "frames": frames, "metrics": metrics}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bid-mode", default="basic", choices=["basic", "multi"])
    ap.add_argument("--cooks", type=int, default=4)
    ap.add_argument("--ticks", type=int, default=30, help="lama pesanan masuk")
    ap.add_argument("--rate", type=float, default=0.8)
    ap.add_argument("--failure", type=float, default=0.0)
    ap.add_argument("--homogeneous", action="store_true")
    ap.add_argument("--seed", type=int, default=9)
    ap.add_argument("--outdir", default=os.path.join(HERE, "web"))
    args = ap.parse_args()

    base = SimConfig(n_cooks=args.cooks, n_ticks=args.ticks, drain_ticks=200, arrival_rate=args.rate,
                     heterogeneous=not args.homogeneous, failure_prob=args.failure,
                     method="cnp", bid_mode=args.bid_mode, seed=args.seed, record_trace=True)
    a = build_trace(base)
    b = build_trace(SimConfig(**{**asdict(base), "fix_stale_bids": True}))

    with open(os.path.join(args.outdir, "compare_template.html"), encoding="utf-8") as f:
        html = f.read()
    html = html.replace("__TRACE_A__", json.dumps(a, ensure_ascii=False))
    html = html.replace("__TRACE_B__", json.dumps(b, ensure_ascii=False))
    out = os.path.join(args.outdir, "compare.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"A: {a['label']} | {len(a['frames'])} tick | tepat waktu {a['metrics']['on_time_rate']:.2f}")
    print(f"B: {b['label']} | {len(b['frames'])} tick | tepat waktu {b['metrics']['on_time_rate']:.2f}")
    print(f"Tersimpan: {out}")


if __name__ == "__main__":
    main()

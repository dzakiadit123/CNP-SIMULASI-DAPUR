"""Tahap A + B: ekspor jejak satu simulasi ke JSON, lalu bangun halaman replay.

Hasil:
  web/trace.json    data jejak (status koki, antrean, pesan per tick)
  web/replay.html   halaman replay mandiri (data tertanam, bisa dibuka dengan klik ganda)

Contoh:
  python export_trace.py                          # CNP dasar
  python export_trace.py --bid-mode basic --fix   # CNP dasar + perbaikan bid basi
  python export_trace.py --method round_robin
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", default="cnp", choices=["cnp", "random", "round_robin"])
    ap.add_argument("--bid-mode", default="basic", choices=["basic", "multi"])
    ap.add_argument("--fix", action="store_true", help="aktifkan koreksi bid basi")
    ap.add_argument("--cooks", type=int, default=4)
    ap.add_argument("--ticks", type=int, default=30, help="lama pesanan masuk")
    ap.add_argument("--rate", type=float, default=0.8)
    ap.add_argument("--failure", type=float, default=0.0)
    ap.add_argument("--homogeneous", action="store_true")
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--outdir", default=os.path.join(HERE, "web"))
    args = ap.parse_args()

    cfg = SimConfig(n_cooks=args.cooks, n_ticks=args.ticks, drain_ticks=200, arrival_rate=args.rate,
                    heterogeneous=not args.homogeneous, failure_prob=args.failure,
                    method=args.method, bid_mode=args.bid_mode, fix_stale_bids=args.fix,
                    seed=args.seed, record_trace=True)
    metrics, frames = run(cfg)

    # detail tugas dan koki dibangun ulang dari seed yang sama (deterministik)
    arrivals = generate_tasks(cfg, random.Random(cfg.seed))
    tasks = {t.id: {"kind": t.kind, "duration": t.duration, "arrival": t.arrival, "deadline": t.deadline}
             for ts in arrivals.values() for t in ts}
    cooks = [{"id": c.id, "skills": {k: round(v, 2) for k, v in c.skills.items()},
              "specialty": [k for k, v in c.skills.items() if v > 1.0]} for c in make_cooks(cfg)]

    label = cfg.method if cfg.method != "cnp" else f"cnp_{cfg.bid_mode}" + ("_fix" if cfg.fix_stale_bids else "")
    trace = {"label": label, "config": asdict(cfg), "kinds": TASK_KINDS, "tasks": tasks,
             "cooks": cooks, "frames": frames, "metrics": metrics}

    os.makedirs(args.outdir, exist_ok=True)
    with open(os.path.join(args.outdir, "trace.json"), "w", encoding="utf-8") as f:
        json.dump(trace, f, ensure_ascii=False)

    with open(os.path.join(args.outdir, "template.html"), encoding="utf-8") as f:
        html = f.read().replace("__TRACE_JSON__", json.dumps(trace, ensure_ascii=False))
    out = os.path.join(args.outdir, "replay.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Metode: {label} | {len(frames)} tick | {len(tasks)} pesanan")
    print(f"Tersimpan: {os.path.join(args.outdir, 'trace.json')}")
    print(f"Tersimpan: {out}  (buka dengan klik ganda di browser)")


if __name__ == "__main__":
    main()

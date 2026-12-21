"""Tahap 3D-2: bangun halaman dapur 3D yang digerakkan data simulasi.

Hasil:  web/kitchen3d.html  (data tertanam; butuh internet untuk memuat Three.js dari CDN)

Contoh:
  python export_kitchen3d.py
  python export_kitchen3d.py --seed 3 --crash-prob 0.05
"""
import argparse
import json
import os
from dataclasses import asdict

from export_dashboard import build_trace
from sim.config import SimConfig

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=9)
    ap.add_argument("--crash-prob", type=float, default=0.03, help="peluang crash koki per tick untuk versi demo crash")
    ap.add_argument("--outdir", default=os.path.join(HERE, "web"))
    args = ap.parse_args()

    # 4 koki, sesuai 4 stasiun di adegan 3D
    base = SimConfig(n_cooks=4, n_ticks=30, drain_ticks=200, arrival_rate=0.8, heterogeneous=True,
                     method="cnp", bid_mode="basic", seed=args.seed, record_trace=True)
    traces = [
        build_trace(base),
        build_trace(SimConfig(**{**asdict(base), "fix_stale_bids": True})),
        build_trace(SimConfig(**{**asdict(base), "fix_stale_bids": True, "failure_prob": args.crash_prob})),
    ]
    with open(os.path.join(args.outdir, "kitchen3d_template.html"), encoding="utf-8") as f:
        html = f.read().replace("__NAV__", "").replace("__KITCHEN_JSON__", json.dumps({"traces": traces}, ensure_ascii=False))
    out = os.path.join(args.outdir, "kitchen3d.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    for t in traces:
        print(f"{t['label']:<22} {len(t['frames'])} tick | {len(t['tasks'])} pesanan")
    print(f"Tersimpan: {out}")


if __name__ == "__main__":
    main()

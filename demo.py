"""Demo kecil: 3 koki, ~10 pesanan, tampilkan log pesan per tick + metrik.

Jalankan:  python demo.py
Coba juga: python demo.py --method random
           python demo.py --bid-mode multi --fix --hetero
           python demo.py --bid-mode multi --failure 0.05
"""
import argparse

from sim.config import SimConfig
from sim.engine import run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", default="cnp", choices=["cnp", "random", "round_robin"])
    ap.add_argument("--bid-mode", default="basic", choices=["basic", "multi"])
    ap.add_argument("--fix", action="store_true", help="aktifkan koreksi bid basi")
    ap.add_argument("--failure", type=float, default=0.0)
    ap.add_argument("--hetero", action="store_true")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    cfg = SimConfig(n_cooks=3, n_ticks=10, drain_ticks=100, arrival_rate=1.0,
                    method=args.method, bid_mode=args.bid_mode, fix_stale_bids=args.fix,
                    failure_prob=args.failure, heterogeneous=args.hetero,
                    seed=args.seed, record_trace=True)
    metrics, trace = run(cfg)

    for snap in trace:
        if not snap["messages"] and not snap["new_tasks"]:
            continue
        print(f"--- tick {snap['tick']} ---")
        if snap["new_tasks"]:
            print(f"  pesanan baru: {snap['new_tasks']}")
        for m in snap["messages"]:
            print(f"  {m['type']:<8} {m['from']:>8} -> {m['to']:<8} (tugas {m['task']})")

    print("\n=== METRIK ===")
    for k, v in metrics.items():
        print(f"  {k:<26} {v:.3f}" if isinstance(v, float) else f"  {k:<26} {v}")


if __name__ == "__main__":
    main()

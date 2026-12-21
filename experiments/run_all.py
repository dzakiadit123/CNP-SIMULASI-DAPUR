"""Jalankan semua skenario x metode x seed, simpan ke results/raw.csv.

Jalankan dari folder project:
    python -m experiments.run_all             # 30 seed (penuh)
    python -m experiments.run_all --quick     # 5 seed (cek cepat)
"""
import argparse
import csv
import os
import time
from dataclasses import replace

from sim.config import SimConfig
from sim.engine import run

# Konfigurasi dasar semua skenario
BASE = SimConfig(n_cooks=8, arrival_rate=1.0, heterogeneous=True, failure_prob=0.0)

# nama metode -> override konfigurasi
METHODS = {
    # pembanding sederhana
    "random":              dict(method="random", realloc=True),
    "round_robin":         dict(method="round_robin", realloc=True),
    "round_robin_lat":     dict(method="round_robin", realloc=True, alloc_delay=2),  # DIAGNOSTIK latensi
    # CNP
    "cnp_basic":           dict(method="cnp", bid_mode="basic", realloc=True),       # BASELINE
    "cnp_basic_fix":       dict(method="cnp", bid_mode="basic", realloc=True, fix_stale_bids=True),
    "cnp_multi":           dict(method="cnp", bid_mode="multi", realloc=True),
    "cnp_multi_fix":       dict(method="cnp", bid_mode="multi", realloc=True, fix_stale_bids=True),
    "cnp_multi_norealloc": dict(method="cnp", bid_mode="multi", realloc=False),
    "cnp_full":            dict(method="cnp", bid_mode="multi", realloc=True, use_reputation=True),
}

# metode yang dipakai pada uji sensitivitas
SENS_METHODS = ["round_robin", "cnp_basic", "cnp_basic_fix", "cnp_multi", "cnp_multi_fix"]

# nama skenario -> dict(param, variations, base (opsional), methods (opsional, default semua))
SCENARIOS = {
    "S1_skala": dict(
        param="n_cooks",
        variations=[dict(n_cooks=n, arrival_rate=round(0.15 * n, 3)) for n in (3, 5, 10, 20)]),
    "S2_beban": dict(
        param="arrival_rate",
        variations=[dict(arrival_rate=r) for r in (0.5, 1.0, 1.5, 2.0, 2.5)]),
    "S3_kegagalan": dict(
        param="failure_prob",
        variations=[dict(failure_prob=p) for p in (0.0, 0.005, 0.01, 0.02, 0.03)]),
    "S4_heterogenitas": dict(
        param="heterogeneous",
        variations=[dict(heterogeneous=h) for h in (False, True)]),
    # uji bobot reputasi: weight 0 harus identik dengan cnp_multi
    "S5_reputasi": dict(
        param="reputation_weight",
        base=dict(failure_prob=0.02),
        variations=[dict(reputation_weight=w) for w in (0.0, 1.0, 3.0, 10.0)],
        methods=["cnp_multi", "cnp_full"]),
    # ---------------- PENDALAMAN EKSPERIMEN ----------------
    # S6: sama dengan S5, tetapi keandalan koki berbeda-beda (ada koki stabil dan koki rawan crash)
    "S6_reputasi_bervariasi": dict(
        param="reputation_weight",
        base=dict(failure_prob=0.02, failure_varied=True),
        variations=[dict(reputation_weight=w) for w in (0.0, 1.0, 3.0, 10.0)],
        methods=["cnp_multi", "cnp_full"]),
    # S7, S8: sensitivitas parameter pada beban cukup tinggi (lambda = 1.5)
    "S7_sens_antrean": dict(
        param="max_queue",
        base=dict(arrival_rate=1.5),
        variations=[dict(max_queue=q) for q in (3, 5, 8)],
        methods=SENS_METHODS),
    "S8_sens_tenggat": dict(
        param="deadline_slack",
        base=dict(arrival_rate=1.5),
        variations=[dict(deadline_slack=d) for d in (2.0, 3.0, 4.0)],
        methods=SENS_METHODS),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--quick", action="store_true", help="pakai 5 seed")
    ap.add_argument("--out", default="results/raw.csv")
    args = ap.parse_args()
    n_seeds = 5 if args.quick else args.seeds

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    rows = []
    start = time.time()
    for sc_name, sc in SCENARIOS.items():
        param = sc["param"]
        method_names = sc.get("methods", list(METHODS))
        for var in sc["variations"]:
            for m_name in method_names:
                for seed in range(n_seeds):
                    cfg = replace(BASE, **sc.get("base", {}), **var, **METHODS[m_name], seed=seed)
                    metrics, _ = run(cfg)
                    rows.append({"scenario": sc_name, "param": param, "value": var[param],
                                 "method": m_name, "seed": seed, **metrics})
        print(f"[{time.time() - start:6.1f}s] {sc_name} selesai")

    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Tersimpan: {args.out} ({len(rows)} baris)")


if __name__ == "__main__":
    main()

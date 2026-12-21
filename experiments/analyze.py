"""Baca results/raw.csv -> summary.csv, paired_diff.csv, dan grafik di results/plots/.

Jalankan:  python -m experiments.analyze
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy.stats import wilcoxon

METRICS = {
    "on_time_rate": "Tugas selesai tepat waktu (rasio)",
    "mean_completion_time_pen": "Waktu penyelesaian (tick, gagal dihitung)",
    "util_std": "Ketimpangan utilisasi koki (std)",
    "messages_per_task": "Jumlah pesan per tugas",
    "completion_rate": "Tugas selesai (rasio)",
}

# (kandidat, pembanding): selisih dihitung per seed (berpasangan, karena tugas & koki sama)
PAIRS = [
    ("cnp_basic_fix", "cnp_basic"),        # efek perbaikan bid basi (basic)
    ("cnp_multi_fix", "cnp_multi"),        # efek perbaikan bid basi (multi)
    ("cnp_multi", "cnp_basic"),            # efek bid multi-faktor
    ("cnp_basic", "round_robin_lat"),      # CNP vs round-robin dengan latensi yang sama
    ("cnp_basic_fix", "round_robin_lat"),
    ("cnp_basic", "round_robin"),
    ("cnp_multi_fix", "round_robin"),
    ("cnp_full", "cnp_multi"),             # efek reputasi
    ("cnp_multi", "cnp_multi_norealloc"),  # efek realokasi
]
PAIR_METRICS = ["on_time_rate", "mean_completion_time_pen", "util_std", "load_std", "completion_rate"]


def wilcoxon_p(d: pd.Series) -> float:
    """p-value uji Wilcoxon signed-rank (dua sisi) untuk selisih berpasangan.
    Semua selisih nol -> tidak ada perbedaan sama sekali -> p = 1."""
    d = d.dropna()
    if len(d) < 2 or (d == 0).all():
        return 1.0
    try:
        return float(wilcoxon(d, zero_method="wilcox", alternative="two-sided").pvalue)
    except ValueError:
        return float("nan")


def paired_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (scenario, value), g in df.groupby(["scenario", "value"], sort=False):
        for cand, base in PAIRS:
            a = g[g["method"] == cand].set_index("seed")
            b = g[g["method"] == base].set_index("seed")
            common = a.index.intersection(b.index)
            if len(common) < 2:
                continue
            for metric in PAIR_METRICS:
                d = a.loc[common, metric] - b.loc[common, metric]
                se = d.std(ddof=1) / len(d) ** 0.5
                rows.append({"scenario": scenario, "value": value, "candidate": cand, "baseline": base,
                             "metric": metric, "mean_diff": d.mean(),
                             "ci95_low": d.mean() - 1.96 * se, "ci95_high": d.mean() + 1.96 * se,
                             "p_wilcoxon": wilcoxon_p(d), "n_seeds": len(d)})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="results/raw.csv")
    ap.add_argument("--outdir", default="results")
    args = ap.parse_args()

    df = pd.read_csv(args.raw)
    df["value"] = df["value"].astype(str)
    plot_dir = os.path.join(args.outdir, "plots")
    os.makedirs(plot_dir, exist_ok=True)

    keys = ["scenario", "param", "value", "method"]
    cols = list(METRICS) + ["load_std", "mean_completion_time", "failed_no_bid", "failed_queue_full", "failed_cook"]
    summary = df.groupby(keys, sort=False)[cols].agg(["mean", "std"])
    summary.columns = [f"{m}_{s}" for m, s in summary.columns]
    summary.reset_index().to_csv(os.path.join(args.outdir, "summary.csv"), index=False)
    print("Tersimpan: summary.csv")

    paired = paired_table(df)
    paired.to_csv(os.path.join(args.outdir, "paired_diff.csv"), index=False)
    print("Tersimpan: paired_diff.csv (selisih berpasangan + CI 95%)")

    for scenario, sdf in df.groupby("scenario", sort=False):
        param = sdf["param"].iloc[0]
        values = list(dict.fromkeys(sdf["value"]))           # urutan asli
        fig, axes = plt.subplots(1, len(METRICS), figsize=(4.4 * len(METRICS), 3.8))
        for ax, (metric, title) in zip(axes, METRICS.items()):
            for method, mdf in sdf.groupby("method", sort=False):
                g = mdf.groupby("value", sort=False)[metric].agg(["mean", "std"]).reindex(values)
                ax.errorbar(range(len(values)), g["mean"], yerr=g["std"], marker="o", capsize=2,
                            label=method, linewidth=1.2, markersize=3,
                            linestyle="--" if method == "round_robin_lat" else "-")
            ax.set_xticks(range(len(values)))
            ax.set_xticklabels(values)
            ax.set_xlabel(param)
            ax.set_title(title, fontsize=9)
            ax.grid(alpha=0.3)
        axes[0].legend(fontsize=6)
        fig.suptitle(scenario)
        fig.tight_layout()
        fig.savefig(os.path.join(plot_dir, f"{scenario}.png"), dpi=130)
        plt.close(fig)
        print(f"Grafik: {scenario}.png")


if __name__ == "__main__":
    main()

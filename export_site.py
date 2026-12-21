"""Bangun situs statis lengkap di folder site/ (siap deploy ke GitHub Pages / Netlify).

Halaman:
  site/index.html         Dapur 3D yang digerakkan data simulasi
  site/perbandingan.html  Replay berdampingan: CNP tanpa vs dengan perbaikan bid basi
  site/hasil.html         Grafik hasil eksperimen + tabel selisih berpasangan

Prasyarat (sekali saja, atau setiap kali kode simulasi berubah):
  python -m experiments.run_all
  python -m experiments.analyze

Jalankan:
  python export_site.py
  python export_site.py --seed 3
"""
import argparse
import json
import os
from dataclasses import asdict

from export_dashboard import build_trace, load_results
from sim.config import SimConfig

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")

PAGES = [  # (file, judul menu)
    ("index.html", "Dapur 3D"),
    ("perbandingan.html", "Replay perbandingan"),
    ("hasil.html", "Hasil eksperimen"),
]

NAV_CSS = """<style>
.sitenav{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin:0 0 14px;padding:8px 10px;border-radius:12px;
 background:#2b2019;box-shadow:0 2px 8px rgba(0,0,0,.18)}
.sitenav .brand{color:#f6e7d4;font-weight:700;margin-right:8px;font-size:.92rem}
.sitenav a{color:#f1e2cf;text-decoration:none;padding:5px 12px;border-radius:8px;font-size:.9rem}
.sitenav a:hover{background:rgba(255,255,255,.1)}
.sitenav a.on{background:#d9603a;color:#fff}
</style>"""


def nav(active: str) -> str:
    links = "".join(f'<a href="{f}"{" class=on" if f == active else ""}>{t}</a>' for f, t in PAGES)
    return f'{NAV_CSS}<nav class="sitenav"><span class="brand">Dapur CNP</span>{links}</nav>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=9)
    ap.add_argument("--crash-prob", type=float, default=0.03)
    ap.add_argument("--results", default=os.path.join(HERE, "results"))
    ap.add_argument("--outdir", default=os.path.join(HERE, "site"))
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    results = load_results(args.results)
    base = SimConfig(n_cooks=4, n_ticks=30, drain_ticks=200, arrival_rate=0.8, heterogeneous=True,
                     method="cnp", bid_mode="basic", seed=args.seed, record_trace=True)
    basic = build_trace(base)
    fix = build_trace(SimConfig(**{**asdict(base), "fix_stale_bids": True}))
    crash = build_trace(SimConfig(**{**asdict(base), "fix_stale_bids": True, "failure_prob": args.crash_prob}))

    def write(name, html):
        with open(os.path.join(args.outdir, name), "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Tersimpan: {os.path.join(args.outdir, name)}")

    # halaman 3D
    with open(os.path.join(WEB, "kitchen3d_template.html"), encoding="utf-8") as f:
        k3 = f.read()
    write("index.html", k3.replace("__NAV__", nav("index.html"))
          .replace("__KITCHEN_JSON__", json.dumps({"traces": [basic, fix, crash]}, ensure_ascii=False)))

    # halaman replay dan hasil memakai template dashboard, masing-masing satu tab
    with open(os.path.join(WEB, "dashboard_template.html"), encoding="utf-8") as f:
        dash = f.read()
    replay_data = json.dumps({"traces": [basic, fix], "extra": [crash], "results": results}, ensure_ascii=False)
    for name, page, h1 in [("perbandingan.html", "replay", "Replay perbandingan: CNP tanpa vs dengan perbaikan bid basi"),
                           ("hasil.html", "results", "Hasil eksperimen: rata-rata atas banyak seed")]:
        write(name, dash.replace("__NAV__", nav(name)).replace("__H1__", h1)
              .replace("__PAGE__", page).replace("__DASH_JSON__", replay_data))


if __name__ == "__main__":
    main()

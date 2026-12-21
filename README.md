# Contract Net Protocol: Dapur Restoran (KEB 1316, Topik 2)

Simulasi multi-agen diskret (per tick). Seorang manajer mengalokasikan pesanan ke koki
lewat Contract Net Protocol (CNP). CNP standar dikembangkan dengan empat fitur, lalu
dibandingkan dengan baseline dan dengan alokasi sederhana (acak dan round-robin).

Ringkasan lengkap proyek (model, eksperimen, uji statistik, kesimpulan) ada di
**`proyek_cnp_dapur.ipynb`**.

## Persiapan
Python 3.9 atau lebih baru.
```bash
pip install -r requirements.txt
```
Untuk membuka notebook, pasang juga Jupyter (`pip install notebook`) atau gunakan VS Code.

Semua perintah di bawah dijalankan **dari folder project ini** (folder yang berisi `sim/`).

## Menjalankan
| Perintah | Hasil |
|---|---|
| `python demo.py` | Demo kecil: 3 koki, log pesan per tick, dan metrik |
| `python demo.py --bid-mode multi --fix --hetero --failure 0.05` | Demo dengan fitur pengembangan |
| `python -m experiments.run_all --quick` | Semua skenario dengan 5 seed (cek cepat) |
| `python -m experiments.run_all` | Semua skenario dengan 30 seed (sekitar 1 menit) |
| `python -m experiments.analyze` | `results/summary.csv`, `results/paired_diff.csv`, grafik di `results/plots/` |
| `python export_site.py` | Situs web tiga halaman di folder `site/` (siap deploy) |
| `python export_kitchen3d.py` | Halaman dapur 3D saja (`web/kitchen3d.html`) |
| `python export_dashboard.py` | Dashboard satu halaman dengan tab (`web/dashboard.html`) |

Urutan lengkap untuk menghasilkan ulang semua hasil:
```bash
python -m experiments.run_all
python -m experiments.analyze
python export_site.py
```
Untuk seed yang sama, hasilnya selalu identik (deterministik).

## Dataset
Proyek ini **tidak memakai dataset eksternal**. Pesanan dan karakteristik koki dibangkitkan
secara sintetis dari seed (`sim/tasks.py`, `sim/engine.py`), sehingga setiap metode melihat
pesanan dan koki yang sama. Data hasil eksperimen tersimpan di `results/raw.csv`.

## Struktur
```
sim/config.py               semua parameter dan toggle fitur (SimConfig)
sim/messages.py             tipe pesan: ANNOUNCE, BID, REFUSE, AWARD, RESULT, FAIL
sim/tasks.py                Task + generator pesanan (Poisson)
sim/agents.py               Cook (kontraktor) dan Manager
sim/engine.py               loop simulasi + bus pesan (delay 1 tick)
sim/metrics.py              metrik evaluasi
experiments/run_all.py      definisi skenario dan metode, menjalankan semua kombinasi x seed
experiments/analyze.py      ringkasan, selisih berpasangan (CI 95% + uji Wilcoxon), grafik
proyek_cnp_dapur.ipynb      notebook ringkasan seluruh proyek
demo.py                     demo kecil di terminal
export_site.py              situs web (dapur 3D, replay perbandingan, hasil eksperimen)
export_kitchen3d.py         halaman dapur 3D saja
export_dashboard.py         dashboard satu halaman
export_trace.py, export_compare.py   replay sederhana (tahap awal visualisasi)
web/                        template halaman web
results/                    keluaran eksperimen
site/                       keluaran export_site.py
```

## Desain singkat
- **Protokol CNP:** tick t: ANNOUNCE ke semua koki; t+1: koki membalas BID atau REFUSE
  (antrean penuh); t+2: manajer memilih bid terkecil dan mengirim AWARD; t+3: koki menerima.
  Koki yang selesai mengirim RESULT, koki yang crash mengirim FAIL.
  Tidak ada bid atau antrean penuh: coba lagi setelah `retry_delay`, maksimal `max_attempts`.
- **Baseline:** `cnp_basic`, bid = panjang antrean.
- **Fitur pengembangan** (masing-masing bisa dinyalakan atau dimatikan di `SimConfig`):

| Kode | Fitur | Toggle |
|---|---|---|
| F1 | Bid multi-kriteria: estimasi waktu selesai sesuai keahlian koki + penalti jika diperkirakan terlambat | `bid_mode="multi"` |
| F2 | Reputasi: penalti `reputation_weight x (1 - reputasi)` pada bid | `use_reputation=True` |
| F3 | Realokasi tugas saat koki crash | `realloc=True` |
| F4 | Koreksi bid basi (kontribusi utama): AWARD yang dikirim setelah koki membuat bid ditambahkan ke bid koki tersebut | `fix_stale_bids=True` |

- **Opsi lingkungan:** `heterogeneous` (koki punya spesialisasi), `failure_prob` (peluang crash
  per tick), `failure_varied` (keandalan koki berbeda-beda, rata-rata tetap `failure_prob`).
- **Metode pembanding:** `random`, `round_robin`, dan `round_robin_lat` (round-robin ditunda
  2 tick, untuk memisahkan efek latensi protokol dari efek bid basi).
- **Adil:** batas antrean (`max_queue`) berlaku untuk semua metode, dan semua metode memakai
  seed yang sama.

## Skenario (`experiments/run_all.py`)
Konfigurasi dasar: 8 koki heterogen, laju pesanan 1,0 per tick, tanpa kegagalan, 30 seed.

| Skenario | Variasi | Metode |
|---|---|---|
| S1_skala | jumlah koki 3, 5, 10, 20 (beban per koki tetap) | semua |
| S2_beban | laju pesanan 0,5 sampai 2,5 | semua |
| S3_kegagalan | peluang crash 0 sampai 0,03 | semua |
| S4_heterogenitas | koki seragam vs spesialis | semua |
| S5_reputasi | bobot reputasi 0, 1, 3, 10 (crash 0,02, semua koki sama) | cnp_multi, cnp_full |
| S6_reputasi_bervariasi | seperti S5, tetapi keandalan koki berbeda-beda | cnp_multi, cnp_full |
| S7_sens_antrean | batas antrean 3, 5, 8 (laju 1,5) | round_robin dan 4 varian CNP |
| S8_sens_tenggat | `deadline_slack` 2, 3, 4 (laju 1,5) | round_robin dan 4 varian CNP |

S6 sampai S8 adalah pendalaman eksperimen.

## Metrik
| Metrik | Arti |
|---|---|
| `on_time_rate` | rasio tugas yang selesai sebelum tenggat |
| `completion_rate` | rasio tugas yang selesai |
| `mean_completion_time_pen` | rata-rata waktu penyelesaian; tugas gagal dihitung sampai simulasi berakhir |
| `util_std` | ketimpangan utilisasi antarkoki (adil untuk koki heterogen) |
| `messages_per_task` | biaya komunikasi |
| `load_std`, `makespan`, `utilization`, `crashes`, `failed_*` | metrik pendukung |

`mean_completion_time` (hanya tugas yang selesai) tetap tersedia, tetapi bias jika banyak tugas gagal.

## Membaca hasil
- `results/summary.csv`: rata-rata dan simpangan baku per skenario, nilai parameter, dan metode.
- `results/paired_diff.csv`: selisih per seed antar dua metode, dengan **CI 95%** dan
  **p-value uji Wilcoxon signed-rank** (`p_wilcoxon`). Selisih dianggap signifikan jika p < 0,05.
- `results/plots/`: satu gambar per skenario.

## Temuan utama (30 seed)
- F4 menaikkan ketepatan waktu CNP standar dari 95,1% ke 99,3% (konfigurasi dasar) dan dari
  79,8% ke 91,2% (laju 1,5). Tidak signifikan lagi saat sistem jenuh (laju 2,0 dan 2,5).
- F1 + F4 (`cnp_multi_fix`) adalah konfigurasi terbaik di hampir semua skenario.
- Tanpa F3, tugas selesai turun ke 83,5% pada peluang crash 0,03; dengan F3 tetap 99,5%.
- F2 (reputasi) tidak membantu, termasuk saat keandalan koki berbeda (S6). Bobot besar merugikan.
- Urutan metode tidak berubah pada variasi batas antrean dan tenggat (S7, S8).

Pembahasan lengkap ada di notebook.

## Situs web
`python export_site.py` menghasilkan folder `site/`:
- `index.html`: dapur 3D yang memutar ulang simulasi (butuh internet untuk memuat Three.js).
- `perbandingan.html`: replay `cnp_basic` dan `cnp_basic_fix` berdampingan.
- `hasil.html`: grafik interaktif semua skenario dan tabel selisih berpasangan.

Unggah seluruh folder `site/` ke Netlify atau GitHub Pages. Setelah kode atau hasil berubah,
jalankan ulang `export_site.py` lalu unggah lagi.

## Keterbatasan dan pengembangan lanjutan
- Lingkungan abstrak dengan parameter yang ditentukan sendiri.
- Delay pesan tetap 1 tick; delay acak dan pesan hilang belum diuji.
- Reputasi diperbarui per pesan FAIL, sehingga satu crash bisa dihukum berkali-kali.
  Pembaruan per kejadian crash adalah perbaikan yang wajar.
- *Focused addressing* (ANNOUNCE hanya ke sebagian koki) belum diimplementasikan.

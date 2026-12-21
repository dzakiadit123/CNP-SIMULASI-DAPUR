"""Konfigurasi simulasi. Semua parameter eksperimen ada di sini."""
from dataclasses import dataclass

# jenis tugas -> durasi dasar (tick) pada koki berkecepatan 1.0
TASK_KINDS = {
    "minuman": 2,
    "pembuka": 3,
    "penutup": 4,
    "utama": 6,
}


@dataclass
class SimConfig:
    # --- lingkungan ---
    n_cooks: int = 5
    n_ticks: int = 300            # lama pesanan masuk
    drain_ticks: int = 300        # waktu tambahan untuk menyelesaikan sisa tugas
    arrival_rate: float = 0.8     # rata-rata pesanan baru per tick (Poisson)
    deadline_slack: float = 3.0   # tenggat = arrival + ceil(slack*durasi) + base
    deadline_base: int = 6

    # --- agen koki ---
    heterogeneous: bool = False   # False: semua koki identik, True: punya spesialisasi
    failure_prob: float = 0.0     # peluang koki "crash" per tick (rata-rata antarkoki)
    failure_varied: bool = False  # PENDALAMAN: keandalan koki berbeda-beda. Peluang crash tiap koki =
                                  # failure_prob x faktor, faktor tersebar rata 0..2 (rata-rata tetap failure_prob)
    downtime: int = 10            # lama koki mati setelah crash (tick)
    max_queue: int = 5            # batas antrean. CNP: koki menolak menawar. Semua metode:
                                  # AWARD ke koki yang penuh ditolak (FAIL "full") lalu dicoba lagi

    # --- metode alokasi ---
    method: str = "cnp"           # "random" | "round_robin" | "cnp"
    bid_mode: str = "basic"       # "basic" (bid = jumlah antrean) | "multi" (estimasi selesai + tenggat)
    fix_stale_bids: bool = False  # PENGEMBANGAN: manajer mengoreksi bid dengan AWARD yang masih di jalan
    use_reputation: bool = False  # manajer menambah penalti bid untuk koki yang sering gagal
    reputation_weight: float = 10.0
    realloc: bool = True          # tugas yang gagal (koki crash) dialokasikan ulang
    max_attempts: int = 4
    retry_delay: int = 2          # jeda sebelum mencoba lagi (tidak ada bid / antrean penuh)
    alloc_delay: int = 0          # DIAGNOSTIK: tunda alokasi random/round_robin (meniru latensi CNP)

    # --- lain-lain ---
    seed: int = 0
    record_trace: bool = False    # simpan jejak per tick (untuk demo / visualisasi web)

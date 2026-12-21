"""Tipe pesan antaragen. Pesan yang dikirim di tick t diterima di tick t+1."""
from dataclasses import dataclass, field

ANNOUNCE = "ANNOUNCE"  # manajer -> semua koki : ada tugas baru
BID = "BID"            # koki -> manajer       : penawaran (cost lebih kecil = lebih baik)
REFUSE = "REFUSE"      # koki -> manajer       : menolak menawar (antrean penuh)
AWARD = "AWARD"        # manajer -> koki       : tugas diberikan
RESULT = "RESULT"      # koki -> manajer       : tugas selesai
FAIL = "FAIL"          # koki -> manajer       : tugas gagal (koki crash)


@dataclass
class Message:
    type: str
    sender: str
    receiver: str
    task_id: int
    payload: dict = field(default_factory=dict)

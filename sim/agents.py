"""Agen: Cook (kontraktor) dan Manager (manajer CNP)."""
from __future__ import annotations

import math

from .config import SimConfig
from .messages import ANNOUNCE, AWARD, BID, FAIL, REFUSE, RESULT, Message
from .tasks import Task


class Cook:
    """Kontraktor. Menjawab ANNOUNCE dengan BID/REFUSE, mengerjakan tugas FIFO."""

    def __init__(self, idx: int, cfg: SimConfig, rng, skills: dict[str, float], failure_prob: float | None = None):
        self.id = f"koki{idx}"
        self.cfg = cfg
        self.rng = rng
        self.skills = skills              # jenis tugas -> kecepatan (lebih besar = lebih cepat)
        self.failure_prob = cfg.failure_prob if failure_prob is None else failure_prob
        self.status = "ACTIVE"            # ACTIVE | DOWN
        self.down_left = 0
        self.queue: list[dict] = []       # tugas menunggu: {"task_id","kind","duration"}
        self.current: dict | None = None
        self.remaining = 0
        # statistik
        self.done_count = 0
        self.crash_count = 0
        self.busy_ticks = 0

    # ---------- util ----------
    def time_for(self, kind: str, duration: int) -> int:
        return max(1, math.ceil(duration / self.skills[kind]))

    def load(self) -> int:
        return len(self.queue) + (1 if self.current else 0)

    def backlog(self) -> int:
        total = self.remaining if self.current else 0
        return total + sum(self.time_for(t["kind"], t["duration"]) for t in self.queue)

    # ---------- handler pesan ----------
    def _on_announce(self, m: Message, tick: int) -> list[Message]:
        if self.status == "DOWN":
            return []                                  # koki mati: diam saja
        if self.load() >= self.cfg.max_queue:
            return [Message(REFUSE, self.id, m.sender, m.task_id)]
        kind, duration, deadline = m.payload["kind"], m.payload["duration"], m.payload["deadline"]
        own_time = self.time_for(kind, duration)       # waktu koki ini mengerjakan tugas tsb
        if self.cfg.bid_mode == "basic":
            # CNP dasar: bid hanya berdasarkan seberapa penuh antrean
            cost = float(self.load())
        else:
            # CNP pengembangan: estimasi waktu selesai (pakai keahlian sendiri) + penalti telat
            est = self.backlog() + own_time
            cost = float(est)
            if tick + 2 + est > deadline:              # +2: delay pesan AWARD
                cost += 20.0
        return [Message(BID, self.id, m.sender, m.task_id, {"cost": cost, "own_time": own_time})]

    def _on_award(self, m: Message) -> list[Message]:
        if self.status == "DOWN":
            return [Message(FAIL, self.id, m.sender, m.task_id, {"reason": "down"})]
        if self.load() >= self.cfg.max_queue:          # berlaku untuk SEMUA metode (adil)
            return [Message(FAIL, self.id, m.sender, m.task_id, {"reason": "full"})]
        self.queue.append({"task_id": m.task_id, "kind": m.payload["kind"],
                           "duration": m.payload["duration"]})
        return []

    # ---------- loop per tick ----------
    def step(self, tick: int, inbox: list[Message]) -> list[Message]:
        out: list[Message] = []
        for m in inbox:
            if m.type == ANNOUNCE:
                out += self._on_announce(m, tick)
            elif m.type == AWARD:
                out += self._on_award(m)

        if self.status == "DOWN":
            self.down_left -= 1
            if self.down_left <= 0:
                self.status = "ACTIVE"
            return out

        if self.failure_prob > 0 and self.rng.random() < self.failure_prob:
            return out + self._crash()

        return out + self._work(tick)

    def _crash(self) -> list[Message]:
        self.status = "DOWN"
        self.down_left = self.cfg.downtime
        self.crash_count += 1
        lost = ([self.current] if self.current else []) + self.queue
        self.current, self.remaining, self.queue = None, 0, []
        return [Message(FAIL, self.id, "manager", t["task_id"], {"reason": "crash"}) for t in lost]

    def _work(self, tick: int) -> list[Message]:
        if self.current is None and self.queue:
            self.current = self.queue.pop(0)
            self.remaining = self.time_for(self.current["kind"], self.current["duration"])
        if self.current is None:
            return []
        self.busy_ticks += 1
        self.remaining -= 1
        if self.remaining <= 0:
            msg = Message(RESULT, self.id, "manager", self.current["task_id"], {"done_tick": tick})
            self.done_count += 1
            self.current = None
            return [msg]
        return []


class Manager:
    """Manajer. Mengalokasikan tugas dengan CNP / random / round-robin."""

    id = "manager"
    REP_ALPHA = 0.3

    def __init__(self, cfg: SimConfig, cook_ids: list[str], tasks: dict[int, Task], rng):
        self.cfg = cfg
        self.cook_ids = cook_ids
        self.tasks = tasks
        self.rng = rng
        self.rr_index = 0
        self.reputation = {c: 1.0 for c in cook_ids}
        self.to_allocate: list[Task] = []
        self.retry_queue: list[tuple[int, Task]] = []
        # task_id -> {"t": tick announce, "bids": [(cook, cost, own_time)]}
        self.announced: dict[int, dict] = {}
        # catatan AWARD yang baru dikirim: (tick_kirim, koki, tambahan_beban). Dipakai fix_stale_bids.
        self.award_log: list[tuple[int, str, float]] = []

    # ---------- util ----------
    def _task_payload(self, t: Task) -> dict:
        return {"kind": t.kind, "duration": t.duration, "deadline": t.deadline}

    def _update_reputation(self, cook: str, success: bool) -> None:
        a = self.REP_ALPHA
        self.reputation[cook] = (1 - a) * self.reputation[cook] + a * (1.0 if success else 0.0)

    def _adjusted_cost(self, cook: str, cost: float) -> float:
        if not self.cfg.use_reputation:
            return cost
        return cost + self.cfg.reputation_weight * (1.0 - self.reputation[cook])

    def _stale_correction(self, cook: str, announce_tick: int) -> float:
        """Bid dibuat di tick announce+1 dan hanya melihat AWARD yang dikirim <= announce_tick.
        AWARD yang dikirim setelahnya belum terlihat oleh koki, jadi ditambahkan ke bid."""
        return sum(inc for (ts, c, inc) in self.award_log if c == cook and ts >= announce_tick + 1)

    def _give_up_or_retry(self, t: Task, tick: int, reason: str) -> None:
        if t.attempts < self.cfg.max_attempts:
            t.status = "waiting"
            self.retry_queue.append((tick + self.cfg.retry_delay, t))
        else:
            t.status, t.fail_reason = "failed", reason

    # ---------- loop per tick ----------
    def step(self, tick: int, inbox: list[Message], new_tasks: list[Task]) -> list[Message]:
        out: list[Message] = []

        for t in new_tasks:
            if self.cfg.method != "cnp" and self.cfg.alloc_delay > 0:
                t.status = "waiting"                   # diagnostik: meniru latensi CNP
                self.retry_queue.append((tick + self.cfg.alloc_delay, t))
            else:
                t.status = "allocating"
                self.to_allocate.append(t)

        # 1) proses pesan masuk
        for m in inbox:
            t = self.tasks[m.task_id]
            if m.type == BID:
                rec = self.announced.get(m.task_id)
                if rec is not None:                    # bid yang telat diabaikan
                    rec["bids"].append((m.sender, m.payload["cost"], m.payload["own_time"]))
            elif m.type == RESULT:
                t.status, t.done_tick = "done", m.payload["done_tick"]
                self._update_reputation(m.sender, True)
            elif m.type == FAIL:
                t.assigned_to = None
                if m.payload.get("reason") == "full":
                    # bukan kegagalan koki: cuma antrean penuh, coba lagi nanti
                    self._give_up_or_retry(t, tick, "queue_full")
                else:
                    self._update_reputation(m.sender, False)
                    if self.cfg.realloc and t.attempts < self.cfg.max_attempts:
                        t.status = "allocating"
                        self.to_allocate.append(t)
                    else:
                        t.status, t.fail_reason = "failed", "cook_failed"
            # REFUSE: cukup dihitung sebagai pesan, tidak perlu aksi

        # 2) keputusan CNP untuk announce yang bid-nya sudah lengkap (t + 2)
        self.award_log = [e for e in self.award_log if e[0] >= tick - 4]
        for tid in list(self.announced):
            rec = self.announced[tid]
            if tick < rec["t"] + 2:
                continue
            del self.announced[tid]
            t = self.tasks[tid]
            bids = rec["bids"]
            if bids:
                self.rng.shuffle(bids)                 # pecah seri secara acak

                def score(b):
                    cook, cost, _ = b
                    if self.cfg.fix_stale_bids:
                        cost += self._stale_correction(cook, rec["t"])
                    return self._adjusted_cost(cook, cost)

                winner, _, own_time = min(bids, key=score)
                increment = own_time if self.cfg.bid_mode == "multi" else 1.0
                self.award_log.append((tick, winner, float(increment)))
                t.status, t.assigned_to = "assigned", winner
                out.append(Message(AWARD, self.id, winner, tid, self._task_payload(t)))
            else:
                self._give_up_or_retry(t, tick, "no_bid")

        # 3) tugas yang siap dicoba lagi
        ready = [t for (when, t) in self.retry_queue if when <= tick]
        self.retry_queue = [(w, t) for (w, t) in self.retry_queue if w > tick]
        self.to_allocate.extend(ready)

        # 4) alokasi tugas baru / yang perlu dialokasikan ulang
        for t in self.to_allocate:
            t.attempts += 1
            if self.cfg.method == "cnp":
                t.status = "announced"
                self.announced[t.id] = {"t": tick, "bids": []}
                out += [Message(ANNOUNCE, self.id, c, t.id, self._task_payload(t)) for c in self.cook_ids]
            else:
                if self.cfg.method == "random":
                    cook = self.rng.choice(self.cook_ids)
                else:  # round_robin
                    cook = self.cook_ids[self.rr_index % len(self.cook_ids)]
                    self.rr_index += 1
                t.status, t.assigned_to = "assigned", cook
                out.append(Message(AWARD, self.id, cook, t.id, self._task_payload(t)))
        self.to_allocate = []
        return out

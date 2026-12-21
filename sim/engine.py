"""Loop simulasi diskret (per tick) + bus pesan."""
from __future__ import annotations

import random
from collections import Counter, defaultdict

from .agents import Cook, Manager
from .config import TASK_KINDS, SimConfig
from .metrics import compute
from .tasks import generate_tasks


def make_cooks(cfg: SimConfig) -> list[Cook]:
    kinds = list(TASK_KINDS)
    skill_rng = random.Random(cfg.seed + 7)
    # peluang crash per koki: sama semua, atau tersebar 0..2 x rata-rata (urutan diacak per seed)
    n = cfg.n_cooks
    factors = [2 * j / (n - 1) for j in range(n)] if (cfg.failure_varied and n > 1) else [1.0] * n
    random.Random(cfg.seed + 21).shuffle(factors)
    cooks = []
    for i in range(cfg.n_cooks):
        if cfg.heterogeneous:
            # rata-rata kecepatan dijaga ~1.0 supaya adil dengan koki seragam
            skills = {k: skill_rng.uniform(0.5, 0.8) for k in kinds}
            for k in skill_rng.sample(kinds, 2):        # 2 spesialisasi
                skills[k] = skill_rng.uniform(1.2, 1.6)
        else:
            skills = {k: 1.0 for k in kinds}
        cooks.append(Cook(i, cfg, random.Random(cfg.seed * 1000 + i + 1), skills,
                          failure_prob=cfg.failure_prob * factors[i]))
    return cooks


def run(cfg: SimConfig) -> tuple[dict, list]:
    """Jalankan satu simulasi. Return (metrik, trace).
    trace hanya terisi kalau cfg.record_trace = True."""
    arrivals = generate_tasks(cfg, random.Random(cfg.seed))
    tasks = {t.id: t for ts in arrivals.values() for t in ts}
    cooks = make_cooks(cfg)
    manager = Manager(cfg, [c.id for c in cooks], tasks, random.Random(cfg.seed + 13))

    in_flight: list[tuple[int, object]] = []   # (tick diterima, pesan)
    msg_counts: Counter = Counter()
    trace: list[dict] = []
    max_tick = cfg.n_ticks + cfg.drain_ticks
    ticks_run = 0

    for tick in range(max_tick):
        ticks_run = tick + 1

        # kirim pesan yang jatuh tempo ke inbox masing-masing
        inboxes = defaultdict(list)
        still = []
        for deliver, m in in_flight:
            if deliver <= tick:
                inboxes[m.receiver].append(m)
            else:
                still.append((deliver, m))
        in_flight = still

        out = manager.step(tick, inboxes["manager"], arrivals.get(tick, []))
        for c in cooks:
            out += c.step(tick, inboxes[c.id])

        for m in out:
            msg_counts[m.type] += 1
            in_flight.append((tick + 1, m))

        if cfg.record_trace:
            trace.append({
                "tick": tick,
                "new_tasks": [t.id for t in arrivals.get(tick, [])],
                "messages": [{"type": m.type, "from": m.sender, "to": m.receiver, "task": m.task_id}
                             for m in out],
                "cooks": [{"id": c.id, "status": c.status,
                           "current": c.current["task_id"] if c.current else None,
                           "queue": [t["task_id"] for t in c.queue]} for c in cooks],
            })

        if tick >= cfg.n_ticks and all(t.status in ("done", "failed") for t in tasks.values()):
            break

    metrics = compute(tasks, cooks, msg_counts, ticks_run)
    return metrics, trace

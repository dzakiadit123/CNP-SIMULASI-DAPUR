"""Tugas (pesanan) dan generatornya."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .config import TASK_KINDS, SimConfig


@dataclass
class Task:
    id: int
    kind: str
    duration: int
    arrival: int
    deadline: int
    status: str = "new"   # new | allocating | announced | assigned | waiting | done | failed
    assigned_to: str | None = None
    attempts: int = 0
    done_tick: int | None = None
    fail_reason: str | None = None


def poisson(rng, lam: float) -> int:
    """Sampler Poisson (Knuth). Cukup untuk lam kecil (< 30)."""
    limit = math.exp(-lam)
    k, p = 0, 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= limit:
            return k - 1


def generate_tasks(cfg: SimConfig, rng) -> dict[int, list[Task]]:
    """Buat semua tugas di awal, supaya semua metode melihat tugas yang SAMA
    untuk seed yang sama (perbandingan adil)."""
    kinds = list(TASK_KINDS)
    arrivals: dict[int, list[Task]] = {}
    tid = 0
    for tick in range(cfg.n_ticks):
        for _ in range(poisson(rng, cfg.arrival_rate)):
            kind = rng.choice(kinds)
            duration = max(1, TASK_KINDS[kind] + rng.randint(-1, 1))
            deadline = tick + math.ceil(cfg.deadline_slack * duration) + cfg.deadline_base
            arrivals.setdefault(tick, []).append(Task(tid, kind, duration, tick, deadline))
            tid += 1
    return arrivals

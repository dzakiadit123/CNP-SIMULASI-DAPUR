"""Perhitungan metrik evaluasi dari hasil satu run."""
from __future__ import annotations

import statistics


def compute(tasks, cooks, msg_counts, ticks_run: int) -> dict:
    total = len(tasks)
    done = [t for t in tasks.values() if t.status == "done"]
    failed = [t for t in tasks.values() if t.status == "failed"]
    unfinished = total - len(done) - len(failed)
    on_time = sum(1 for t in done if t.done_tick <= t.deadline)
    completion_times = [t.done_tick - t.arrival for t in done]
    # Waktu penyelesaian yang "jujur": tugas gagal / belum selesai dihitung sampai simulasi berakhir
    penalized = [((t.done_tick if t.status == "done" else ticks_run) - t.arrival) for t in tasks.values()]
    loads = [c.done_count for c in cooks]
    utils = [c.busy_ticks / ticks_run for c in cooks] if ticks_run else [0.0]
    msgs_total = sum(msg_counts.values())

    def n_failed(reason):
        return sum(1 for t in failed if t.fail_reason == reason)

    return {
        "total_tasks": total,
        "completed": len(done),
        "failed": len(failed),
        "unfinished": unfinished,
        "completion_rate": len(done) / total if total else 0.0,
        "on_time_rate": on_time / total if total else 0.0,
        # hanya tugas yang selesai (bias kalau banyak yang gagal, baca bersama completion_rate)
        "mean_completion_time": statistics.fmean(completion_times) if completion_times else float("nan"),
        # semua tugas (gagal dihitung sampai akhir simulasi), lebih adil untuk membandingkan metode
        "mean_completion_time_pen": statistics.fmean(penalized) if penalized else float("nan"),
        "makespan": (max(t.done_tick for t in done) + 1) if done else 0,
        # std jumlah tugas selesai per koki (tidak adil untuk koki heterogen: koki cepat memang boleh dapat lebih)
        "load_std": statistics.pstdev(loads) if len(loads) > 1 else 0.0,
        # std utilisasi (waktu sibuk) per koki: ukuran keseimbangan beban yang adil untuk koki heterogen
        "util_std": statistics.pstdev(utils) if len(utils) > 1 else 0.0,
        "utilization": sum(c.busy_ticks for c in cooks) / (len(cooks) * ticks_run) if ticks_run else 0.0,
        "messages_total": msgs_total,
        "messages_per_task": msgs_total / total if total else 0.0,
        "crashes": sum(c.crash_count for c in cooks),
        "failed_no_bid": n_failed("no_bid"),
        "failed_queue_full": n_failed("queue_full"),
        "failed_cook": n_failed("cook_failed"),
    }

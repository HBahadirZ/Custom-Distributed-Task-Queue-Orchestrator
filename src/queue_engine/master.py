"""Process supervisor: spawns worker pool and handles graceful shutdown."""

from __future__ import annotations

import multiprocessing as mp
import os
import signal
import sys
import time

from queue_engine.worker import run_worker_entry


def _env_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def main() -> None:
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    queue_key = os.environ.get("QUEUE_KEY", "task_queue")
    task_key_prefix = os.environ.get("TASK_KEY_PREFIX", "task:")
    broker_timeout = _env_int("BROKER_TIMEOUT_SECONDS", 5)
    concurrency = _env_int("WORKER_CONCURRENCY", max(1, mp.cpu_count() - 1))

    shutdown_event = mp.Event()
    workers: list[mp.Process] = []

    def handle_signal(signum: int, frame) -> None:
        del signum, frame
        print("[master] Shutdown signal received; draining workers...", flush=True)
        shutdown_event.set()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    print(f"[master] Starting {concurrency} worker process(es)...", flush=True)
    for i in range(concurrency):
        proc = mp.Process(
            target=run_worker_entry,
            name=f"worker-{i}",
            args=(redis_url, queue_key, task_key_prefix, broker_timeout, shutdown_event),
            daemon=False,
        )
        proc.start()
        workers.append(proc)

    try:
        while any(p.is_alive() for p in workers):
            if shutdown_event.is_set():
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        shutdown_event.set()

    shutdown_event.set()
    join_timeout = _env_int("WORKER_JOIN_TIMEOUT_SECONDS", 30)
    for proc in workers:
        proc.join(timeout=join_timeout)
        if proc.is_alive():
            print(f"[master] Terminating worker {proc.name}...", flush=True)
            proc.terminate()
            proc.join(timeout=5)

    print("[master] All workers stopped.", flush=True)


if __name__ == "__main__":
    mp.set_start_method("spawn", force=True)
    main()
    sys.exit(0)

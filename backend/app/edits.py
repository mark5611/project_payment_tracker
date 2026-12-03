"""Which entries are being edited right now, so an admin can't mark them as paid mid-edit.

The edit form says "still editing" every EDIT_HEARTBEAT seconds; a lock nobody renews runs out after LOCK_FOR
(a closed tab or a lost connection never blocks payments for long). Kept in memory (the app runs as one
process); after a restart open edit forms take their lock again with the next heartbeat.
"""
import threading
import time

LOCK_FOR = 60  # seconds
_locks: dict[int, tuple[int, int, float]] = {}  # job id -> (worker id, company id, expires at)
_lock = threading.Lock()


def _drop_expired(current: float) -> None:
    for job_id in [job_id for job_id, (_, _, expires) in _locks.items() if expires <= current]:
        del _locks[job_id]


def start(job_id: int, worker_id: int, company_id: int) -> None:
    """Starts or renews the edit lock on one entry."""
    with _lock:
        _locks[job_id] = (worker_id, company_id, time.monotonic() + LOCK_FOR)


def stop(job_id: int) -> None:
    with _lock:
        _locks.pop(job_id, None)


def worker_is_editing(worker_id: int, company_id: int) -> bool:
    """True while the worker has one of this company's entries open in an edit form."""
    with _lock:
        _drop_expired(time.monotonic())
        return any(owner == worker_id and company == company_id for owner, company, _ in _locks.values())

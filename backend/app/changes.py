"""A change counter per company, so open pages can cheaply ask "has anything changed?" every few seconds.

Kept in memory (the app runs as one process). The start-up id makes every version different after a restart,
so pages always reload once when the server comes back.
"""
import secrets
import threading

BOOT_ID = secrets.token_hex(4)
_counters: dict[int, int] = {}
_lock = threading.Lock()


def bump(company_id: int) -> None:
    """Call after a change other people in the company should see (jobs, payments, workers)."""
    with _lock:
        _counters[company_id] = _counters.get(company_id, 0) + 1


def version(company_id: int) -> str:
    with _lock:
        return f"{BOOT_ID}-{_counters.get(company_id, 0)}"

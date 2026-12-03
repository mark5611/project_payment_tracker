"""A change counter per company, so open pages can cheaply ask "has anything changed?" every few seconds.

Kept in memory (the app runs as one process). The start-up id makes every version different after a restart,
so pages always reload once when the server comes back.
"""
import secrets
import threading

BOOT_ID = secrets.token_hex(4)
_counters: dict[int, int] = {}
# Per account: invites and memberships, which only that worker sees
_user_counters: dict[int, int] = {}
_lock = threading.Lock()


def bump(company_id: int) -> None:
    """Call after a change other people in the company should see (jobs, payments, workers)."""
    with _lock:
        _counters[company_id] = _counters.get(company_id, 0) + 1


def bump_user(user_id: int) -> None:
    """Call after a change to one worker's invites or companies."""
    with _lock:
        _user_counters[user_id] = _user_counters.get(user_id, 0) + 1


def version(company_ids: list[int], user_id: int) -> str:
    """One version over every company the user sees, plus their own invites."""
    with _lock:
        parts = [f"{c}.{_counters.get(c, 0)}" for c in sorted(company_ids)]
        return f"{BOOT_ID}-{_user_counters.get(user_id, 0)}-{'-'.join(parts)}"

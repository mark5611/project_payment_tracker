"""Password hashing with scrypt (in Python's standard library).

Stored form: scrypt$<n>$<r>$<p>$<salt hex>$<hash hex>. Each password gets its own random salt, and scrypt is
deliberately slow and memory-hungry, so a stolen database can't be turned back into passwords in any useful time.
"""
import hashlib
import hmac
import secrets

N, R, P = 2 ** 15, 8, 1  # about 32 MB and ~0.1 s per hash
KEY_LENGTH = 32
MAX_MEMORY = 64 * 1024 * 1024

MIN_LENGTH = 8
MAX_LENGTH = 128


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=MAX_MEMORY, dklen=KEY_LENGTH)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${N}${R}${P}${salt.hex()}${_scrypt(password, salt, N, R, P).hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, expected = stored.split("$")
        if scheme != "scrypt":
            return False
        actual = _scrypt(password, bytes.fromhex(salt), int(n), int(r), int(p))
    except ValueError:
        return False
    return hmac.compare_digest(actual, bytes.fromhex(expected))


# Checked when the user doesn't exist, so a wrong username takes as long as a wrong password
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))

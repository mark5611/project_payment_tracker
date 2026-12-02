"""Reads backend/.env into the environment, so every setting lives in one file on the server.

Values already set in the real environment win over the file (handy for tests and one-off runs).
The file is plain KEY=value lines; # starts a comment; quotes around a value are removed.
"""
import os
from pathlib import Path

ENV_FILE = Path(os.environ.get("SETTLED_ENV_FILE", Path(__file__).resolve().parent.parent / ".env"))


def load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line == "" or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export "):].strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            # Comment after an unquoted value
            value = value.split(" #", 1)[0].rstrip()
        os.environ.setdefault(key, value)


load_env_file(ENV_FILE)

# APP_ENV=production turns on the production behaviour (no /docs, HTTPS-only header, serving the built pages)
PRODUCTION = os.environ.get("APP_ENV", "development").lower() == "production"

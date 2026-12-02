#!/usr/bin/env bash
# Starts Settled in production mode on this machine.
#   ./start.sh            build the pages, update the database, run the server on localhost:8000
#   ./start.sh --tunnel   the same, plus a temporary Cloudflare Quick Tunnel (random trycloudflare.com address)
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f backend/.env ]; then
    echo "backend/.env is missing. Copy backend/.env.example to backend/.env and fill it in." >&2
    exit 1
fi

echo "==> Building the frontend"
(cd frontend && npm ci --no-audit --no-fund && npm run build)

echo "==> Preparing the backend"
cd backend
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
.venv/bin/pip install --quiet -r requirements.txt
.venv/bin/alembic upgrade head

if [ "${1:-}" = "--tunnel" ]; then
    echo "==> Starting a Quick Tunnel; its address appears below (look for trycloudflare.com)"
    cloudflared tunnel --no-autoupdate --url http://localhost:8000 &
    TUNNEL_PID=$!
    trap 'kill $TUNNEL_PID 2>/dev/null' EXIT
fi

echo "==> Starting Settled on http://localhost:8000"
# One process only: rate limits and the email sender live in memory. Only this machine can connect;
# visitors arrive through the tunnel. --no-proxy-headers: the real visitor address comes from
# CF-Connecting-IP (see client_ip in app/auth.py), not from X-Forwarded-For.
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers

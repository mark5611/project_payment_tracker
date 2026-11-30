# PaymentTracker

Vue 3 (Vite) frontend + FastAPI / SQLModel backend, SQLite database with Alembic migrations.

## First-time setup

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
cd ../frontend
npm install
```

## Run (two terminals)

```bash
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend && npm run dev
```

Open http://localhost:5173. Vite forwards `/api/*` to the backend on port 8000.
API docs: http://localhost:8000/docs

## Changing the database schema

Edit `backend/app/models.py`, then:

```bash
cd backend
.venv/bin/alembic revision --autogenerate -m "describe the change"
.venv/bin/alembic upgrade head
```

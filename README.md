# Settled

Vue 3 (Vite) frontend + FastAPI / SQLModel backend, SQLite database with Alembic migrations.

## Accounts, companies and workers

- **Companies** are created from the login page (**Create company**). The person creating it becomes its admin. An admin account belongs to that one company.
- **Workers register on their own** (**Register as worker**). One worker account can work for any number of companies, e.g. a freelancer.
- **Usernames are unique across the whole app**, and everyone logs in with just username and password.
- **Inviting:** on the **Workers** tab, the admin types a username. Up to 5 matching worker accounts show while typing, and a name with no match says so. The worker gets the invite in the app and nothing changes until they answer.
  - An unanswered invite can be **reminded once**. The reminder shows on the worker's Companies tab like the unpaid-jobs badge.
  - After a **refusal**, the same company can invite again after 7 days. The worker can also **refuse and block**: then that company can't invite them until they unblock it.
  - The admin can **cancel** an open invite, and **remove** a worker.
- **Workers' Companies tab:** open invites (**Join**, **Refuse**, **Refuse and block**), the companies they work for (**Leave**), and former and blocked companies.
- **Leaving or being removed:** the worker can't make new entries for that company, or edit or delete the old ones. The company keeps the jobs, and unpaid ones can still be paid. The worker still sees their own past jobs there.
- **New Entry** has a **Company** field. The last company used is the default; with only one company it's picked automatically and the field is hidden.
- **Completed Jobs:** workers see one section per company (and can filter by company). Each admin sees only their own company's jobs and payments.
- Workers' quick prices and saved detail cards are their own and shared across their companies.

Code: `backend/app/members.py` (search, invites, companies), the `membership` table, `frontend/src/components/CompaniesTab.vue` and `WorkersTab.vue`.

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

After pulling these changes, run `.venv/bin/alembic upgrade head` in `backend` before starting the server.

## Running in production (self-hosted, Cloudflare Tunnel)

In production the backend also serves the built pages, so `http://localhost:8000` is the whole app, and Cloudflare Tunnel forwards visitors to it. Nothing on the machine needs an open port; Cloudflare provides HTTPS.

**Settings** live in `backend/.env` (never committed). Copy `backend/.env.example` and fill it in. `APP_ENV=production` turns on production mode: `/docs` is off, HTTPS-only header, built pages served. Values set in the real environment win over the file.

**First time on the machine** (needs Python 3.12+, Node.js and `cloudflared`):

```bash
git clone <repo> settled && cd settled
cp backend/.env.example backend/.env    # then edit it
./start.sh
```

`start.sh` builds the frontend, installs the backend packages, runs the database migrations and starts the server on `127.0.0.1:8000` (one process; only this machine can connect to it). To update later: `git pull`, stop the server, back up the database (see Backups below; updates can change the database), run `./start.sh` again.

**Temporary address (no domain yet):** `./start.sh --tunnel` also starts a Cloudflare Quick Tunnel and prints a random `https://….trycloudflare.com` address. It changes on every restart, so update `APP_URL` in `.env` to match if you need working email links. For testing only.

**With the domain:** in Cloudflare Zero Trust → Networks → Tunnels, open the `settled` tunnel → Public hostname → `settled.com`, type `HTTP`, URL `localhost:8000`. Run `cloudflared` as a service (the install command on the tunnel page does this) and plain `./start.sh`.

**Keep it running:** the machine must stay on and awake (emails are sent by the server). On Linux, run `start.sh`'s last command as a systemd service; on macOS, turn off sleep and use a launchd agent.

**Backups:** copy the database daily to somewhere off the machine (e.g. Cloudflare R2), using SQLite's safe copy while the app runs:

```bash
sqlite3 backend/paymenttracker.db ".backup backup-$(date +%F).db"
```

## Live updates

Open pages ask the server every 15 seconds (and when you return to the tab) whether anything changed: `GET /api/changes` returns a version made of the counters of every company the user sees, plus the worker's own invites (`backend/app/changes.py`, in memory). Only when it changed are jobs, payments, workers and companies reloaded, in place: open groups, filters and half-filled forms stay as they are. Admins see a "n new entries" note. **Mark as paid** sends the unpaid jobs the admin saw (each with its edit revision); if anything is different on the server (a new, deleted or edited entry), nothing is paid and the list refreshes.

**Editing entries:** workers can edit their own unpaid entries (not after they're paid). Saving an edit sends no new email. While a worker has one of a company's entries open in the edit form, that company's admin can't mark the worker as paid and is told to try again in a minute. The form checks in every 20 seconds, and a closed tab stops blocking after 60 seconds (`backend/app/edits.py`, in memory).

## Email notifications

Everyone manages their own email address and notifications under **My account** (top right):
- **Email address:** a new address gets a confirmation link (valid for 24 hours) and is only used once the link is opened. A confirmed address is also needed to reset a forgotten password.
- **Workers** can get an email when their jobs are marked as paid: how many jobs, and the total per currency.
- **Admins** can get an email when a worker makes a new entry: the job, price, quantity and up to 3 detail labels (labels only, never the values). Admins choose one email per entry, an hourly summary, or a daily summary at an hour they pick (Budapest time; change with `APP_TIMEZONE`). Summaries with no new entries aren't sent.
- **Undo:** emails wait 5 minutes. If the payment is undone or the entry deleted in that time, nothing is sent. Undoing later sends nothing either.
- **Unsubscribe:** every email has an unsubscribe link (asks for one click; works without logging in), plus the one-click "Unsubscribe" button mail apps show.
- Emails are in the language the user last used the app in.

How it works: `backend/app/emails.py` (texts, queue, summaries) and `backend/app/mailer.py` (sending). Emails wait in the `outboxemail` table; a background task in the server checks it every 30 seconds. If sending fails, it's retried up to 5 times (the error is kept in `last_error`); the app itself keeps working.

### Until a mail service is set up

Nothing is sent: each email is printed in the backend's terminal instead (`[mail] Not sent (MAIL_MODE=log)`), including confirmation and password reset links. Copy a link from there into the browser to confirm an address or reset a password while developing. **Password reset only really works once email is live.**

### Going live with real email

1. **Get a domain.** Recommended: Cloudflare Registrar (sold at cost, free DNS). For a `.hu` domain, register it at a Hungarian registrar (e.g. Rackhost, Tárhely.eu) and point its DNS to Cloudflare.
2. **Choose a sending service.** Recommended: **Brevo** (EU company, EU data storage, free tier). Alternatives: Postmark (best delivery, paid), Resend (free tier, US), Amazon SES (cheapest at volume, more setup). Check current free-tier limits.
3. **Verify your domain** in the service. It gives you DNS records to add in Cloudflare: **SPF** and **DKIM** (proves the mail is really from you), and add a **DMARC** record (e.g. `v=DMARC1; p=none; rua=mailto:you@settled.com`). Without these, emails go to spam.
4. **Set these in `backend/.env`** (see `backend/.env.example`), then restart the backend:

```bash
MAIL_MODE=smtp
SMTP_HOST=smtp-relay.brevo.com   # from your provider
SMTP_PORT=587                    # 587 (STARTTLS) or 465 (SSL)
SMTP_USERNAME=...                # from your provider
SMTP_PASSWORD=...                # from your provider; keep it out of git
MAIL_FROM="Settled <noreply@settled.com>"
APP_URL=https://settled.com   # used in the links inside emails
```

5. Send yourself a confirmation email and check it doesn't land in spam.

## Security

### What is in place
- **Passwords.** Everyone logs in with username and password (at least 8 characters). Passwords are stored only as scrypt hashes with a random salt per password (`backend/app/passwords.py`), so a stolen database doesn't reveal them. Login gives the same error for a wrong username or password, and takes the same time either way.
  - Everyone sets their own password when registering. Admins can't set or see workers' passwords.
  - Everyone can change their own password (under **My account**). Their other devices are logged out; the current one stays logged in.
  - **Forgot password:** the login page emails a reset link (valid for 1 hour, one use, only the hash is stored) to the account's confirmed address. The answer is the same whether or not the account exists. Using the link logs the account out everywhere else. Accounts without a confirmed email can't reset.
  - Accounts created before passwords existed have none yet. If logged in, they see a prompt to set one. Otherwise, the first password they log in with becomes their password, so **every account should get a password soon**: until then, anyone who knows the username can claim it.
- **Hashed sign-in tokens.** The database stores only a SHA-256 hash of each token, so a copy of the database can't be used to log in. Tokens don't expire.
- **Token rotation.** Every time the app loads, it swaps its token for a new one (`POST /api/auth/refresh`). A replaced token keeps working for 60 seconds, so other open tabs and requests already on their way don't fail. If a replaced token is used after that, someone has a copy of it: all of that user's sign-ins are ended and they log in again.
- **Rate limiting.** Login allows 10 attempts per minute per address, changing your password 10, creating a company or registering a worker 5, "forgot password" 5 per 10 minutes, and the admins' username search 120 per minute. The counters are kept in memory and reset when the server restarts. Behind Cloudflare Tunnel the visitor's real address comes from the `CF-Connecting-IP` header, trusted only on requests from the machine itself (`client_ip` in `auth.py`).
- **Input limits.** Task name up to 200 characters, quantity up to 1,000,000, and up to 20 custom details per job. The same limits are in `models.py` and `NewEntry.vue`.
- **Content Security Policy and security headers.** The CSP is in `frontend/index.html` and is also sent as a header with `frame-ancestors 'none'`, along with `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy` (`backend/app/web.py`). In production, HSTS too.
- **Production mode.** `/docs`, `/redoc` and `/openapi.json` are off; the built frontend is served by the backend; HTTPS comes from Cloudflare.
- **Scoping.** Every request is checked on the server for role and company. A company only sees a worker's entries for that company, and only after the worker accepted its invite.
- **Email.** Addresses are confirmed by a link before any notification is sent to them; only the link's hash is stored. Confirmation emails are limited to 5 per user per hour; confirm and unsubscribe links to 20 tries per minute per address. Text from users is escaped in emails, and line breaks are removed from subjects.

### Still open (fix before or soon after a wider launch)
- [ ] **Accounts from before passwords.** Until each one sets a password, anyone who knows the username can claim it. Once all have one, remove the "first login sets the password" path in `login()` in `main.py`.
- [ ] **Password reset needs real email.** Until `MAIL_MODE=smtp` is set up, reset links only appear in the server log, and an account without a confirmed email can't be recovered without editing the database by hand.
- [ ] **CORS.** None is configured, so only the same origin works. If the frontend is ever served from another domain, add an explicit allowlist, never `*`.
- [ ] **Token in `localStorage`.** Readable by any script that manages to run on the page (the CSP makes this unlikely). Consider an httpOnly, Secure, SameSite cookie; that then needs CSRF protection.
- [ ] **Open registration.** Anyone can create companies and worker accounts; consider an approval or CAPTCHA step.
- [ ] **Usernames and company names can be found out.** Registration says when a name is taken, and admins' search lists worker usernames (that's how invites work). Login and "forgot password" don't reveal accounts.
- [ ] **One server process only.** The email sender runs inside the web server. With several processes (e.g. `uvicorn --workers 4`), each would send the same emails; move the sender into its own process first.
- [ ] **Failed emails.** Emails that fail 5 times stay in `outboxemail` with their `last_error` and aren't retried; nothing alerts you yet.
- [ ] **Database file and backups.** `paymenttracker.db` isn't encrypted. Restrict file permissions, back it up regularly and keep backups somewhere protected.

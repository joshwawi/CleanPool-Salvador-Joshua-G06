# CleanPool: Bulk Cleaning Service Marketplace

**Live site:** https://cleanpool-salvador-joshua-g06.onrender.com  
**Repository:** https://github.com/joshwawi/CleanPool-Salvador-Joshua-G06  
**Final SRS/SDD:** `docs/CleanPool-Salvador-Joshua-G06-SRS.pdf`

Free hosting sleeps when unused, so the first page load can take about a minute.

## Test accounts (test passwords only)
| Role | Email | Password |
|---|---|---|
| Client | client1@cleanpool.test | CleanPool#2026 |
| Client | client2@cleanpool.test | CleanPool#2026 |
| Provider | provider@cleanpool.test | CleanPool#2026 |
| Admin | admin@cleanpool.test | CleanPool#2026 |

## Deployment steps (Render + Supabase)
1. Create a Supabase project, open **Connect**, and copy the **Session pooler** host, port (5432), user and database.
2. On Render choose **New > Web Service**, connect this repository and select the `main` branch.
3. Set Language `Python 3`, Build Command `bash build.sh`, Start Command `gunicorn cleanpool.wsgi:application`, plan Free.
4. Add the environment variables `SECRET_KEY`, `DEBUG=False`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_SSLMODE=require`.
5. Deploy. `build.sh` installs packages, runs `collectstatic` and `migrate`, and loads the demo data.
6. Open the HTTPS link and test each role, the core feature, and an invalid URL (custom 404).

`ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and secure cookies include the Render domain automatically
(`RENDER_EXTERNAL_HOSTNAME`). On another host, set `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and `COOKIE_SECURE=True`.
Static files are served by WhiteNoise. Profile photos are stored in PostgreSQL.

**Phase 1 – Account Feature** (Django + PostgreSQL/Supabase).
Registration, login/logout with lockout (BR-03), suspension check (BR-04), role-based dashboards (Client / Provider / Admin), and own-profile view/edit.

## Local setup
```bash
py -3.12 -m venv venv           # use Python 3.12; Django 5.1 tests fail on 3.15
venv\Scripts\activate          # Windows  (source venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
cp .env.example .env           # then fill in your PostgreSQL / Supabase credentials
python manage.py migrate
python manage.py createsuperuser   # creates the Admin role account
python manage.py seed_demo         # optional: demo accounts + sample service/pool
python manage.py runserver
```

## Running the tests
```bash
python manage.py test            # all tests (accounts + pools), ~75 tests
python manage.py test pools      # core feature only
```
Tests automatically use a throw-away in-memory SQLite database, so they never need CREATE DATABASE rights on
PostgreSQL / Supabase and never touch real data. Your `.env` is not needed to run them.

## Roles
- **Client / Provider** – self-register at `/register/`
- **Admin** – created with `createsuperuser` (cannot self-register)

Visiting another role's dashboard URL returns 403; logged-out users are redirected to `/login/`.

## Phase 2 – Core Feature: Pooled Cleaning Bookings

CleanPool lets small businesses **pool** their cleaning needs so they can share one provider's booking and unlock a volume discount.

**Flow**
1. **Provider** creates a *Service* (title, area, price per sqm) and adds *discount tiers* (e.g. 3+ businesses → 10% off), then publishes it.
2. **Client** starts a *Pool* on a published service (location, date, max businesses) and enters their own business and area. Other clients browse open pools and **join** with their own area. The per-sqm rate drops automatically as more businesses join.
3. **Provider** reviews pools on their services and **confirms** (needs at least 2 businesses), **declines**, or marks **completed**. A confirmed pool is locked for members.
4. **Admin** oversees all pools and can cancel any open/confirmed pool.

**CRUD:** Service, PricingTier, Pool and PoolMembership can each be created, read, updated and deleted through the UI by the right role.

**Business rules**
- Only logged-in users; each role sees its own pages (others get 403). Records are tied to their creator by ForeignKey and users can only change their own.
- Pool date must be in the future, 2–50 businesses, area at least 10 sqm, one membership per business per pool, no joining a full/non-open pool.
- Pool can be edited/cancelled by its creator only while open; it can be deleted only if no other business joined.
- A service with pools cannot be deleted (`PROTECT`).

**Models:** `Service` → `PricingTier` (1-N), `Service` → `Pool` (1-N), `Pool` → `PoolMembership` (1-N), `User` → `Service`/`Pool`/`PoolMembership` (1-N).

**Demo accounts** (`python manage.py seed_demo`, password `CleanPool#2026`): `client1@cleanpool.test`, `client2@cleanpool.test`, `provider@cleanpool.test`, `admin@cleanpool.test`.

## Phase 3 – Hardening (no new features)
- **Provider verification (BR-06):** admins verify/revoke providers at `/manage/providers/`; only verified providers can publish services.
- **Validation & errors:** server-side rules on every form (future date within 1 year, 2–50 businesses, area 10–100,000 sqm, tier discounts must rise with pool size, no double booking on the same date), custom 403/404/500/CSRF pages, `get_object_or_404` everywhere.
- **Security:** login + role checked inside each view, records scoped to their owner, POST + CSRF for every change, safe `next` redirect, suspended users logged out immediately, secrets and `DEBUG` only from `.env`.
- **Data integrity:** DB `CHECK` / unique constraints, `PROTECT` on user foreign keys, `transaction.atomic()` + row locks on status changes, redirect-after-POST, `select_related` / `prefetch_related` on list pages, confirmation before destructive actions, pagination (10 per page).

To see the custom 404/500 pages set `DEBUG=False` in `.env` (with `DEBUG=True` Django shows its own debug page).
After pulling Phase 3 run `python manage.py migrate` (adds `accounts 0002` and `pools 0003`), then log in as the admin and verify your provider accounts.

## Git workflow
`main` (stable, no direct commits) ← `develop` (integration) ← work branches created from `develop`:
`fix/<issue>`, `hardening/<area>`, `test/<area>`, each merged through a Pull Request.
Phase 3 branches: `fix/iss-01-provider-verification`, `fix/iss-02-pagination-test-db`, `hardening/validation-errors`,
`hardening/access-control`, `hardening/data-integrity`, `test/core-feature-tests`.

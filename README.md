# Four small SaaS apps + OncoSync billing

Four self-serve Django web apps that solve everyday money / care / record-keeping pain points, each with its own sign-up, Free plan, and paid plan billed through **Polar.sh** (merchant of record — Polar handles sales tax/VAT worldwide and payouts, so no business registration is needed to start charging).

OncoSync (the existing clinical case app, separate repo) has been updated with the same billing app and a Render Blueprint.

| App | Folder | Who it's for / pain point | Free plan | Paid plan | Paid features |
|-----|--------|---------------------------|-----------|-----------|---------------|
| **WarrantyVault** | `warrantyvault/` | Shoppers losing receipts and missing warranty / return windows | Up to 8 items, warranty & return-window countdowns, expiring-soon dashboard | **Pro $4.99/mo** | Unlimited items, receipt photo uploads, CSV export |
| **RentProof** | `rentproof/` | Tenants with no proof of rent paid, deposit disputes, ignored repairs | 1 lease, up to 6 payments, maintenance log, printable payment receipts | **Pro $4.99/mo** | Unlimited leases & payments, photo evidence (move-in / move-out), printable **Proof Pack**, CSV export |
| **CareCircle** | `carecircle/` | Families coordinating meds, appointments and doctor visits for an elderly or sick relative | 1 care recipient, up to 3 active medications, daily dose checklist, appointments, care notes | **Family Pro $8.99/mo** | Unlimited recipients & meds, invite family members by code, printable doctor-visit summary, full dose history |
| **DuesDesk** | `duesdesk/` | Treasurers of clubs, churches, teams and associations chasing dues in spreadsheets/chats | 1 group, up to 15 members, dues tracking per period, outstanding balances | **Pro $12/mo** | Unlimited groups & members, meeting attendance check-in, printable member statements & group report, CSV export |

OncoSync: **Free** up to 10 cases per account, **Pro $19/mo** unlimited (see `C:\Users\benji\oncosync\README.md`).

## Landing pages & mobile-first UI

- Every app has a public **marketing landing page** at `/` for logged-out visitors (signed-in users still see their dashboard): hero + CTA, how-it-works steps, feature cards, Free vs Pro pricing, and a **"More tools from the suite"** section linking to the other four apps. The links use local ports (`8000`–`8004`) in development and `https://<app>.onrender.com` on Render, and can be overridden with `URL_ONCOSYNC`, `URL_WARRANTYVAULT`, `URL_RENTPROOF`, `URL_CARECIRCLE`, `URL_DUESDESK`.
- OncoSync's landing lives at `cases/templates/cases/landing.html`; the other four at `templates/landing.html`.
- **Mobile-first layout:** 16 px inputs (no iOS zoom), ≥44 px touch targets, full-width stacked primary actions on small screens, horizontally scrollable tables, and a thumb-reachable **fixed bottom navigation bar** (Home / primary Add action / Upgrade) on phones for all five apps. OncoSync keeps its existing bottom tab bar.

## Stack

- Django 6.1.4, server-rendered templates, Tailwind CDN, Inter + DM Sans (no build step, no JS bundler).
- SQLite locally; Postgres automatically when `DATABASE_URL` is set (Render injects it).
- Payments: `billing/` app shared by all five apps (Polar hosted checkout + customer portal + signed webhooks). Only external dependency is `requests`.
- WhiteNoise for static files; gunicorn in production; `/healthz/` health endpoint.

```
apps/
├── render.yaml          # Render Blueprint: 4 web services + 4 Postgres databases
├── DEPLOY.md            # Step-by-step deploy on Render
├── LAUNCH_GUIDE.md      # Step-by-step Polar.sh setup to accept real payments
├── ai/                  # Offline AI launcher (start-ai.bat / start-ai.sh) + model notes
├── _kit/                # Source copies of the shared billing/ + localai/ + accounts/ apps (reference)
├── warrantyvault/  (app: vault,  templates/vault/)
├── rentproof/      (app: ledger, templates/ledger/)
├── carecircle/     (app: care,    templates/care/)
└── duesdesk/       (app: dues,    templates/dues/)
```

Each app folder contains `config/` (settings, urls, wsgi), its feature app, `billing/`, `accounts/`, `templates/base.html`, `build.sh`, `.env.example`, `requirements.txt` and `.python-version`.

## Run locally

```powershell
cd C:\Users\benji\apps\warrantyvault   # or rentproof / carecircle / duesdesk
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/ → **Create account** → you are on the Free plan.

### Demo billing mode (default)

With no Polar credentials configured (`POLAR_ACCESS_TOKEN` and `POLAR_PRODUCT_ID` empty) every app runs in **demo mode**:

- The header shows **Upgrade** → pricing page → *Activate Pro (demo)* unlocks every paid feature immediately, no card, no network call.
- The billing page says "demo upgrade" and offers **Reset to Free (demo)**.
- Once `POLAR_ACCESS_TOKEN` + `POLAR_PRODUCT_ID` are set, the same button opens a real Polar hosted checkout and Pro is activated by webhook.

### Environment variables (each app)

Copy `.env.example` to `.env` (loaded automatically; real env vars win).

| Variable | Default | Notes |
|----------|---------|-------|
| `DJANGO_SECRET_KEY` | dev key | Set a long random value in production |
| `DJANGO_DEBUG` | `1` | `0` on Render |
| `DATABASE_URL` | unset → SQLite | `postgresql://...` from Render |
| `APP_BASE_URL` | request host | e.g. `https://warrantyvault.onrender.com` — used for Polar return URLs |
| `POLAR_ACCESS_TOKEN` | empty | Organization Access Token (`polar_oat_...`) |
| `POLAR_PRODUCT_ID` | empty | Product UUID for that app's paid plan |
| `POLAR_WEBHOOK_SECRET` | empty | `whsec_...` from the Polar webhook endpoint |
| `POLAR_SERVER` | `production` | `sandbox` for Polar sandbox |
| `FREE_ITEM_LIMIT` / `FREE_LEASE_LIMIT` / `FREE_PAYMENT_LIMIT` / `FREE_RECIPIENT_LIMIT` / `FREE_MED_LIMIT` / `FREE_GROUP_LIMIT` / `FREE_MEMBER_LIMIT` | 8 / 1 / 6 / 1 / 3 / 1 / 15 | Tune each app's free limits without code changes |
| `MEDIA_ROOT` | `<app>/media` | Where receipt / evidence uploads are stored (set to a persistent disk path on Render, see `DEPLOY.md`) |
| `AI_ENABLED` | `1` locally, `0` on Render | Offline AI panels on/off |
| `AI_BASE_URL` | `http://127.0.0.1:8080` | Local llama.cpp server (start with `ai/start-ai.bat`) |
| `AI_MODEL_NAME` / `AI_MAX_TOKENS` / `AI_TIMEOUT` | `qwen2.5-1.5b-instruct` / `220` / `90` | Model label, answer length cap, request timeout |

## Offline AI (Pro feature, runs on your own computer)

Each app has a `localai/` app that talks to a small local model served by
[llama.cpp](https://github.com/ggml-org/llama.cpp) at `http://127.0.0.1:8080` — **no API key, no cloud,
no data leaves the machine**. Answers stream in as the model writes them.

| App | AI helper | Where it appears |
|-----|-----------|------------------|
| WarrantyVault | *Ask your vault* — questions about warranties, return windows, receipts, claim contacts | Dashboard |
| RentProof | *Draft a message to your landlord* — from lease terms, payments and open issues | Lease page |
| CareCircle | *Today's care briefing* — meds, dose check-offs, appointments, notes | Recipient page |
| DuesDesk | *Draft a payment reminder* and *AI treasurer update* — from real balances & attendance | Member statement, group page |
| OncoSync | *AI handover summary* — facts only summary of a case record | Case page |

Installed on this PC under `C:\Users\benji\ai\` (`llama.cpp\` Windows CPU build + `models\qwen2.5-1.5b-instruct-q4_k_m.gguf`,
~1.1 GB, ~1.2 GB RAM, ~0.5–4 s answers). Start it with `ai\start-ai.bat` (see `ai/README.md`); if it is
not running the panel shows a friendly "not running" note instead of failing. Free users see an
Upgrade prompt; Pro users get the live panel. On Render `AI_ENABLED` is off by default.

## Tests

```bash
cd C:\Users\benji\apps\warrantyvault && python manage.py test    # 29 tests
cd C:\Users\benji\apps\rentproof     && python manage.py test    # 29 tests
cd C:\Users\benji\apps\carecircle    && python manage.py test    # 31 tests
cd C:\Users\benji\apps\duesdesk      && python manage.py test    # 32 tests

# OncoSync (needs a database; sqlite in-memory is enough for tests)
cd C:\Users\benji\oncosync
set DATABASE_URL=sqlite:///:memory:
python manage.py test                                            # 21 tests
```

The suites cover auth, CRUD, every free-limit gate and Pro gate, demo upgrade/unlock, owner isolation, CSV exports, print views, upload gating, the offline AI panels/endpoints (Pro gate, streaming, graceful "not running" message) and (for OncoSync) webhook signature rejection.

## Billing design (shared `billing` app)

- `BillingProfile` (one per user): `plan` (`free`/`pro`), `status` (`none`/`demo`/`active`/`past_due`/`canceled`/`revoked`/`paused`/`refunded`), Polar customer & subscription IDs, `current_period_end`.
- Routes: `/billing/` (upgrade), `/billing/checkout/` (POST), `/billing/success/`, `/billing/portal/` (POST → Polar customer portal), `/billing/demo-reset/` (POST, demo only), `/billing/webhook/` (POST, CSRF-exempt, signature-verified).
- Webhooks: verifies Polar's Standard Webhooks signature (HMAC-SHA256 over `{webhook-id}.{webhook-timestamp}.{body}`, `whsec_` secret base64-decoded, 300 s tolerance, legacy raw-secret keys also accepted) and deduplicates deliveries by `webhook-id` in `WebhookEvent`.
- Events applied: `subscription.active`, `subscription.uncanceled`, `subscription.cycled` → Pro; `subscription.updated`; `subscription.canceled` → keeps Pro until revoked/period end; `subscription.revoked` / `subscription.paused` → Free; `order.paid` → Pro only if the product matches `POLAR_PRODUCT_ID`.
- Free accounts see limits enforced in views (create views redirect to the upgrade page with a friendly message); Pro accounts bypass every gate.

## Deploy

See **`HANDOVER.md`** (what you need to supply and the exact finish line), **`DEPLOY.md`** (GitHub + Render Blueprint) and **`LAUNCH_GUIDE.md`** (Polar account, product, token, webhook, env vars).

> Not yet live: code, migrations, tests, Render Blueprints and docs are ready, but nothing has been pushed to GitHub, created on Render, or connected to a live Polar account yet. Those steps need the owner's GitHub / Render / Polar logins.

# Handover — what is ready and what you need to supply

Everything is built, tested and committed locally. Nothing is pushed or deployed yet because that needs your accounts.

## Status

| Piece | State |
|-------|-------|
| 4 new apps (`warrantyvault`, `rentproof`, `carecircle`, `duesdesk`) | Built, migrations, 121 tests passing (29 + 29 + 31 + 32) |
| OncoSync billing + Render + landing page | Updated, 21 tests passing |
| Marketing landing page at `/` for each app | Done — links to the other four apps |
| Mobile-first layout | Done — bottom nav, stacked full-width actions, 16 px inputs, ≥44 px targets, scrollable tables |
| Offline AI (Pro) | Installed at `C:\Users\benji\ai\`, verified in all 5 apps |
| Polar billing (merchant of record) | Coded + tested; runs in **demo mode** until you add keys |
| Render Blueprints | `apps/render.yaml` (4 apps + 4 Postgres), `oncosync/render.yaml` (1 app + 1 Postgres) |
| Deploy | **Not done** — needs your GitHub, Render and Polar accounts |

## What you need to supply

1. **GitHub** — access to `benjieedroso/oncosync` and a new empty repo for `C:\Users\benji\apps` (suggested name `benji-apps`). Git credentials are already stored on this PC for `benjieedroso`.
2. **Render** — free account connected to GitHub (<https://dashboard.render.com>).
3. **Polar** (optional to go live; apps work without it in demo mode):
   - Polar account + organization (individual is fine; Philippines payouts supported), identity verification and Stripe Connect Express payout account.
   - 5 monthly products ($4.99 / $4.99 / $8.99 / $12 / $19) → one product UUID per app.
   - One Organization Access Token (`polar_oat_…`) with `checkouts:write` + `customer_sessions:write`.
   - 5 webhook endpoints (`https://<service>.onrender.com/billing/webhook/`) → one `whsec_…` secret per app.
   - Start in **Polar Sandbox** (`POLAR_SERVER=sandbox`, test card `4242 4242 4242 4242`), then repeat in production.
4. **Custom domains** (optional) — CNAME records + set `APP_BASE_URL` and `DJANGO_CSRF_TRUSTED_ORIGINS` on each service.
5. **Legal pages** (needed for Polar live approval) — simple Terms, Privacy and Refund/Contact pages linked from the apps.

## Finish line — step by step

### 1. Push the code

```powershell
# Four-app monorepo: create an empty repo on GitHub first, then:
cd C:\Users\benji\apps
git remote add origin https://github.com/benjieedroso/benji-apps.git
git push -u origin main

# OncoSync: commit the billing + AI + landing changes, then push
cd C:\Users\benji\oncosync
git add -A
git commit -m "Add Polar billing, offline AI, landing page and Render blueprint"
git push
```

### 2. Deploy on Render

1. Render Dashboard → **New +** → **Blueprint** → pick `benji-apps` → **Apply**. Creates `warrantyvault`, `rentproof`, `carecircle`, `duesdesk` + 4 Postgres DBs.
2. Render Dashboard → **New +** → **Blueprint** → pick `oncosync` → **Apply**. Creates `oncosync` + `oncosync-db`.
3. On the OncoSync service → **Shell** → `python manage.py createsuperuser` (clinic admin account; there is no public sign-up on OncoSync).
4. Open each app's `/` (landing page) and `/healthz/` (should return `{"ok": true}`).

### 3. Turn on real payments (when ready)

Follow `LAUNCH_GUIDE.md`. For each of the 5 services add:

| Variable | Value |
|----------|-------|
| `APP_BASE_URL` | `https://<service>.onrender.com` (or your custom domain) |
| `POLAR_ACCESS_TOKEN` | `polar_oat_…` (one org token works for all 5) |
| `POLAR_PRODUCT_ID` | that app's product UUID |
| `POLAR_WEBHOOK_SECRET` | that app's `whsec_…` |
| `POLAR_SERVER` | `sandbox` while testing, then `production` (or omit) |

### 4. Photos on Render (WarrantyVault, RentProof)

Free services have an ephemeral disk. For durable uploads upgrade those two services and attach a Persistent Disk mounted at `/var/data`, with `MEDIA_ROOT=/var/data/media` (details in `DEPLOY.md` §5).

## Offline AI (already installed on this PC)

- Location: `C:\Users\benji\ai\llama.cpp\llama-server.exe` + `C:\Users\benji\ai\models\qwen2.5-1.5b-instruct-q4_k_m.gguf` (~1.1 GB, ~1.2 GB RAM, ~0.5–4 s answers on CPU).
- Start it: `C:\Users\benji\apps\ai\start-ai.bat` (leave the window open). Check: `curl http://127.0.0.1:8080/health`.
- How it works: each app's `localai/` app calls the local OpenAI-compatible server at `http://127.0.0.1:8080`; answers stream into the panel. No API key, no cloud, no data leaves the machine.
- Pro-gated in every app. Free users see an upgrade prompt.
- On Render `AI_ENABLED` defaults to `0` (the panel shows "turned off on this deployment"); the rest of the app works normally.
- Reinstall on another machine: `ai/README.md` has download links and settings (`AI_ENABLED`, `AI_BASE_URL`, `AI_MODEL_NAME`, `AI_MAX_TOKENS`, `AI_TIMEOUT`). Any GGUF instruct model works (e.g. Qwen2.5-0.5B for very low-end machines).

## Run locally (all five apps)

Start the AI server first, then in separate terminals:

```powershell
cd C:\Users\benji\apps\warrantyvault && python manage.py runserver 127.0.0.1:8001
cd C:\Users\benji\apps\rentproof     && python manage.py runserver 127.0.0.1:8002
cd C:\Users\benji\apps\carecircle    && python manage.py runserver 127.0.0.1:8003
cd C:\Users\benji\apps\duesdesk      && python manage.py runserver 127.0.0.1:8004
cd C:\Users\benji\oncosync
$env:DATABASE_URL="sqlite:///C:/Users/benji/AppData/Local/Temp/opencode/oncosync_local.sqlite3"
python manage.py runserver 127.0.0.1:8000
```

- OncoSync local admin: `demo` / `demo-pass-2026`.
- All four new apps use local SQLite; the landing pages cross-link on ports 8000–8004 locally and on `*.onrender.com` when `RENDER` is set.
- Demo billing: **Upgrade → Activate Pro (demo)** unlocks Pro with no card; **Reset to Free (demo)** reverses it.

## Free-tier caveats before real customers

- Render free web services sleep after 15 minutes idle (first request takes ~30–60 s to wake).
- Render free Postgres expires 30 days after creation — upgrade the databases to keep data.
- Uploaded photos on free services disappear on redeploy/restart (see step 4 above).
- Add simple Terms / Privacy / Refund pages before submitting Polar for live payouts.

## More docs

- `README.md` — apps, features, env vars, test commands, billing design
- `DEPLOY.md` — GitHub + Render Blueprint details, custom domains, smoke test
- `LAUNCH_GUIDE.md` — Polar products, token, webhooks, sandbox → production
- `ai/README.md` — offline AI install/run details
- `C:\Users\benji\oncosync\README.md` — OncoSync specifics

# Deploy guide — Render + GitHub

Two independent deployments:

| What | Repo | Blueprint |
|------|------|-----------|
| 4 new apps (`warrantyvault`, `rentproof`, `carecircle`, `duesdesk`) | this folder (`C:\Users\benji\apps`) as a new GitHub repo | `apps/render.yaml` |
| OncoSync | existing `benjieedroso/oncosync` repo (`C:\Users\benji\oncosync`) | `oncosync/render.yaml` |

Each Blueprint creates **one free web service + one free Postgres database per app**, injects `DATABASE_URL` and a generated `DJANGO_SECRET_KEY`, sets `DJANGO_DEBUG=0`, and uses:

- build: `bash ./build.sh` → `pip install -r requirements.txt`, `collectstatic --noinput`, `migrate --noinput`
- start: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
- health check: `/healthz/`

You need a GitHub account and a Render account (both free to create; Render asks you to connect GitHub).

---

## 1. Push the four-app repo to GitHub

The repo is already initialised and committed locally. Create an **empty** repo on GitHub (no README, no .gitignore), e.g. `benji-apps`, then:

```powershell
cd C:\Users\benji\apps
git remote add origin https://github.com/<your-github-username>/benji-apps.git
git push -u origin main
```

(Git will ask you to sign in to GitHub the first time.)

## 2. Create the Render Blueprint (four apps)

1. Go to <https://dashboard.render.com> → **New +** → **Blueprint**.
2. Pick the `benji-apps` repo → **Connect**.
3. Render reads `render.yaml` and lists 4 web services + 4 databases: `warrantyvault-db`, `rentproof-db`, `carecircle-db`, `duesdesk-db`. Give the blueprint a name (e.g. `benji-apps`) → **Apply**.
4. Wait for the first builds (a few minutes each). You should get:
   - `https://warrantyvault.onrender.com`
   - `https://rentproof.onrender.com`
   - `https://carecircle.onrender.com`
   - `https://duesdesk.onrender.com`
5. Visit each `/healthz/` URL (should return `{"ok": true}`) and the home page.

Without any further configuration the apps are **live in demo billing mode**: sign-up/login works, and the *Upgrade* button unlocks Pro locally without charging. To take real payments, continue with `LAUNCH_GUIDE.md`.

## 3. Deploy OncoSync

```powershell
cd C:\Users\benji\oncosync
git status                 # review the billing + Render changes
git add -A
git commit -m "Add Polar billing, Pro plan gate and Render blueprint"
git push
```

Then in Render: **New +** → **Blueprint** → pick `benjieedroso/oncosync` → **Apply**. This creates the `oncosync` web service and `oncosync-db` Postgres (health check `/healthz/` returns `ok`).

After the first deploy, open the `oncosync` service → **Shell** and create the admin user:

```bash
python manage.py createsuperuser
```

OncoSync also starts in demo billing mode (Free = 10 cases per account, Pro $19/mo unlocked locally). Add the Polar variables (next section) to take real payments.

---

## 4. Environment variables to add in Render

For each service: Render Dashboard → service → **Environment** → **Add Environment Variable** → Save (the service redeploys). Billing variables are **per app** because every app has its own Polar product.

| Key | Example / source | Notes |
|-----|------------------|-------|
| `APP_BASE_URL` | `https://warrantyvault.onrender.com` | Public base URL (or your custom domain). Used for Polar success/return/portal URLs. |
| `POLAR_ACCESS_TOKEN` | `polar_oat_...` | Organization Access Token (can be shared by all 5 apps if it has access to all products). |
| `POLAR_PRODUCT_ID` | product UUID for **this** app's paid plan | One recurring monthly product per app: $4.99 / $4.99 / $8.99 / $12 / $19. |
| `POLAR_WEBHOOK_SECRET` | `whsec_...` | From this app's webhook endpoint in Polar. |
| `POLAR_SERVER` | `production` | Use `sandbox` while testing with Polar Sandbox (and use sandbox token/product/secret). |

The moment `POLAR_ACCESS_TOKEN` **and** `POLAR_PRODUCT_ID` are non-empty the app leaves demo mode and uses real Polar checkout. `LAUNCH_GUIDE.md` walks through creating the products, token and webhooks.

Optional tuning: `FREE_ITEM_LIMIT`, `FREE_LEASE_LIMIT`, `FREE_PAYMENT_LIMIT`, `FREE_RECIPIENT_LIMIT`, `FREE_MED_LIMIT`, `FREE_GROUP_LIMIT`, `FREE_MEMBER_LIMIT` (new apps), `FREE_CASE_LIMIT` (OncoSync), `MEDIA_ROOT`.

---

## 5. Uploaded photos on Render (WarrantyVault + RentProof)

Receipt photos (WarrantyVault) and evidence photos (RentProof) are stored on disk. **Render's free web services have an ephemeral filesystem**: anything uploaded is lost on the next deploy or restart (and when a free instance spins down after 15 minutes idle).

Options:

- **Recommended for production:** upgrade those two services to a paid instance type (Starter or higher), then add a **Persistent Disk** in the service's **Disks** tab, e.g. name `media`, mount path `/var/data`, size 1 GB, and add env var `MEDIA_ROOT=/var/data/media`. Uploaded files are then served to signed-in users through the app's protected `/media/…` route (works with `DEBUG=0`).
- **Free tier:** the apps still work and photo uploads display during the same instance lifetime, but expect uploads to disappear after deploys/idle spin-down. CSV exports and all text data live in Postgres and are safe.

## 6. Free-tier caveats (important before real customers)

- **Free Postgres expires 30 days after creation.** Render emails you before expiry; upgrade the database to a paid plan (or migrate to another Postgres) to keep data. Free databases also have limited storage/connections — fine for a pilot, not for production.
- **Free web services spin down after 15 minutes without traffic.** The next request takes ~30–60 s to wake (sometimes shows a loading page). Upgrade to Starter for always-on.
- **Custom domains:** service → **Settings** → **Custom Domains**. Add the domain, create the CNAME record Render shows; then set `APP_BASE_URL=https://yourdomain.com`. `https://*.onrender.com` and the `RENDER_EXTERNAL_HOSTNAME` are already allowed for CSRF/hosts, and `APP_BASE_URL` is added automatically to trusted CSRF origins — for custom domains also add `DJANGO_CSRF_TRUSTED_ORIGINS=https://yourdomain.com`.
- **Deploys:** every `git push` to `main` auto-deploys all services in the Blueprint; `build.sh` runs `migrate --noinput` on each deploy.

## 7. Other hosts (Railway / Fly.io)

Any host that runs a Python build + start command works. Use the same values as `render.yaml`:

- Build: `bash ./build.sh` inside the app folder
- Start: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
- Env: `DATABASE_URL`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, optional `POLAR_*`, `APP_BASE_URL`

## 8. Smoke test after deploy

1. Open each app → **Create account** → log in.
2. Free plan: try hitting a limit (e.g. add a 9th item on WarrantyVault) → you should be sent to the Upgrade page with a message.
3. In demo mode: click *Activate Pro (demo)* → the limit is gone and the header shows `★ Pro` / `★ Family Pro`; *Reset to Free (demo)* reverses it.
4. In live mode (after `LAUNCH_GUIDE.md`): click Upgrade → pay with a Polar test card (sandbox) or real card → you return to `/billing/success/` and within seconds the webhook flips the account to Pro. Use *Manage subscription & invoices* to open the Polar customer portal.

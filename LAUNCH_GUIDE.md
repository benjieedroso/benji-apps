# Launch guide — accepting real payments with Polar.sh

All five apps are already wired to **Polar.sh** as the merchant of record. Polar is the legal seller: it collects and remits sales tax / VAT worldwide, issues receipts/invoices, handles refunds and chargebacks, and pays you out. You do **not** need a registered business, tax permits or a payment processor account of your own — an individual account (Philippines is supported for payouts) is enough.

Until you add the Polar variables the apps run in **demo mode** (upgrades are simulated locally). Follow this guide once per environment — start with **Polar Sandbox** (free, fake cards) and then repeat in production.

---

## 0. What you will end up with (per app)

| App | Plan name | Price | Product to create in Polar |
|-----|-----------|-------|----------------------------|
| WarrantyVault | Pro | $4.99 / month | "WarrantyVault Pro" recurring monthly |
| RentProof | Pro | $4.99 / month | "RentProof Pro" recurring monthly |
| CareCircle | Family Pro | $8.99 / month | "CareCircle Family Pro" recurring monthly |
| DuesDesk | Pro | $12 / month | "DuesDesk Pro" recurring monthly |
| OncoSync | Pro | $19 / month | "OncoSync Pro" recurring monthly |

Each Render service gets four values: `APP_BASE_URL`, `POLAR_ACCESS_TOKEN`, `POLAR_PRODUCT_ID`, `POLAR_WEBHOOK_SECRET` (and `POLAR_SERVER=sandbox` while testing).

## 1. Create your Polar account and finish onboarding

1. Sign up at <https://polar.sh> (use the **same login for Sandbox** or create a separate sandbox account at <https://sandbox.polar.sh> — sandbox data is completely separate from production).
2. Create an organization (e.g. "Benji Apps"). Choose the **individual / sole proprietor** option if asked for a business type.
3. Complete onboarding in the Polar dashboard:
   - **Verify identity** — Polar uses **Stripe Identity** (government ID + selfie) for the organization owner.
   - **Connect a payout account** — a **Stripe Connect Express** account where your earnings are paid out to your bank. Philippines is on Polar's supported-country list.
4. Polar reviews organizations before enabling live payouts (they usually want a working website / product pages). Start this early; you can build and test everything in Sandbox in the meantime.

You can also finish onboarding while testing: **sandbox checkouts work immediately with test cards** and do not need real money movement.

## 2. (Recommended) Test with Sandbox first

1. In the **Sandbox** dashboard create the 5 products (step 3), an access token (step 4) and webhook endpoints (step 5), using your Render URLs as webhook targets.
2. On each Render service add the four `POLAR_*` variables with the sandbox values and set `POLAR_SERVER=sandbox` → Save (service redeploys).
3. Sign up as a fresh test user in the app, click **Upgrade → Continue to secure checkout**, pay on Polar's hosted checkout with Stripe's test card:
   - card `4242 4242 4242 4242`, any future expiry date, any CVC, any name/postcode.
4. You are redirected to `/billing/success/`; within a few seconds the `subscription.active` webhook flips the account to Pro (the header shows `★ Pro` / `★ Family Pro`). If it still says "Confirming your payment…", wait a moment and refresh.
5. Open **Manage subscription & invoices** on the billing page → opens the Polar customer portal → cancel there. The app keeps Pro until the period ends / Polar sends `subscription.revoked`, then returns the user to Free.
6. Check Render → service → **Logs** if anything fails; Polar dashboard → **Webhooks** shows each delivery and lets you **Resend** it.

When sandbox works, repeat steps 3–5 in the production Polar dashboard and remove `POLAR_SERVER=sandbox` (or set `POLAR_SERVER=production`).

## 3. Create the products (production dashboard)

Polar dashboard → **Products** → **New product**, once per app:

| Field | Value |
|-------|-------|
| Name | e.g. `WarrantyVault Pro` (use the plan name from the table above, keep the app name in it) |
| Description | short benefit line from the app's upgrade page |
| Pricing | **Fixed price**, amount $4.99 / $4.99 / $8.99 / $12 / $19, **recurring monthly** |
| Currency | USD (matches the `$…/mo` price shown in the app) |

Save each product and copy its **product ID** (a UUID; visible in the dashboard's product page or via `GET https://api.polar.sh/v1/products/` with your token). Each app must get its **own** product ID — `order.paid` events are matched to `POLAR_PRODUCT_ID` per app.

If you ever change a plan's price in the app's `BILLING_PLAN`, update the Polar product price too so the checkout matches what the pricing page shows.

## 4. Create an Organization Access Token

Polar dashboard → **Settings → Access Tokens → Create token**:

- Name: `render-billing` (or one per app if you prefer separate tokens)
- Expiration: **No expiration** is convenient; set a calendar reminder to rotate if you choose an expiry (token replacement = create new token → update Render env var → revoke old token)
- Scopes (the only two API calls the apps make):
  - `checkouts:write` — create hosted checkout sessions (`POST /v1/checkouts/`)
  - `customer_sessions:write` — open the customer portal (`POST /v1/customer-sessions/`)
- Copy the token (`polar_oat_…`) — it is shown only once.

A single token for the organization works for all five apps (the apps live in separate Polar products within the same organization).

## 5. Create webhook endpoints

Polar dashboard → **Settings → Webhooks → Add endpoint**, once per app:

| Field | Value |
|-------|-------|
| Endpoint URL | `https://<service>.onrender.com/billing/webhook/` — e.g. `https://warrantyvault.onrender.com/billing/webhook/` (use your custom domain if you added one) |
| Events | `subscription.active`, `subscription.updated`, `subscription.canceled`, `subscription.uncanceled`, `subscription.cycled`, `subscription.revoked`, `subscription.paused`, `order.paid` — or simply select all `subscription.*` events plus `order.paid` |

After saving, click **Copy Secret** (or open the endpoint → reveal secret): it looks like `whsec_…`. Store it as `POLAR_WEBHOOK_SECRET` for that app.

How the app treats events (already implemented and tested in `billing/services.py`):

- `subscription.active` / `uncanceled` / `cycled` → plan = Pro, status = active (stores Polar customer & subscription IDs, current period end).
- `subscription.updated` → mirrors Polar status (`active`/`trialing` → Pro; `past_due` keeps Pro during grace; `canceled` keeps Pro until period end; `revoked`/`unpaid`/`paused`/`incomplete*` → Free).
- `subscription.canceled` → status `canceled`, **Pro stays** until Polar sends `subscription.revoked` or the period ends.
- `subscription.revoked` / `subscription.paused` → back to Free.
- `order.paid` → Pro (only when the order's product matches the app's `POLAR_PRODUCT_ID`).
- Every delivery is verified (Standard Webhooks HMAC-SHA256 signature, 300 s timestamp tolerance, `whsec_` secret base64-decoded) and deduplicated by `webhook-id`.

## 6. Add the variables in Render

For each service: Render Dashboard → service → **Environment** → add:

| Key | Production value | Sandbox value |
|-----|------------------|---------------|
| `APP_BASE_URL` | `https://<service>.onrender.com` (or `https://yourdomain.com`) | same |
| `POLAR_ACCESS_TOKEN` | `polar_oat_…` from production dashboard | sandbox token |
| `POLAR_PRODUCT_ID` | this app's production product UUID | sandbox product UUID |
| `POLAR_WEBHOOK_SECRET` | `whsec_…` from this app's production webhook endpoint | sandbox secret |
| `POLAR_SERVER` | `production` (or omit) | `sandbox` |

Save → the service redeploys automatically. The upgrade page stops showing the "Billing is in demo mode" notice as soon as both `POLAR_ACCESS_TOKEN` and `POLAR_PRODUCT_ID` are present; the button label becomes "Continue to secure checkout — $X/mo".

## 7. Verify with a real purchase (do this once per app, or once with the cheapest plan first)

1. Create a normal user in the app.
2. Upgrade → Polar checkout → pay with a real card (the $4.99 apps are the cheapest to verify with). Polar shows the total including any tax/VAT for your country.
3. After payment you land on `/billing/success/` showing "Payment received", then Pro features unlock. The Polar dashboard shows the order, customer and active subscription; Polar emails the customer a receipt/invoice automatically.
4. Billing page → **Manage subscription & invoices** opens the Polar customer portal (update card, cancel, download invoices).
5. Cancel the test subscription from the portal and confirm the app drops back to Free once Polar revokes it (or after the period ends).
6. Refund the test order from the Polar dashboard if you want; Polar handles the refund and its webhook.

## 8. Operating notes

- **Payouts:** sales land in your Polar balance; Polar pays out to your Stripe Connect Express account. See Polar dashboard → Finance for balances, payouts and fees.
- **Taxes:** Polar calculates, collects and remits sales tax / VAT as merchant of record and files the required reports; you do not register for tax in customer countries.
- **Back to demo mode:** remove `POLAR_ACCESS_TOKEN` (or `POLAR_PRODUCT_ID`) from a service and redeploy. Do not leave a partially configured setup (token without webhook secret): checkouts would take money but Pro would never activate.
- **Webhook URL changes** (e.g. custom domain): update the endpoint URL in Polar → Settings → Webhooks. The path must stay `/billing/webhook/` (OncoSync included).
- **Rotating secrets/tokens:** create the new value in Polar → update Render env var → verify a purchase/webhook → revoke the old value.
- **Selling in another currency** later: change the Polar product price/currency and the `price` / `tagline` in each app's `BILLING_PLAN` (`config/settings.py`).
- **Support inbox / refunds:** handle refunds and cancellations from the Polar dashboard (customer portal already lets users cancel themselves).
- **Legal pages:** Polar review may look for your site's terms/refund/contact information. Add simple Terms, Privacy and Refund/Contact pages on your marketing site or link them from the apps before submitting for live payouts.

## Quick checklist

- [ ] Polar organization created, identity verified (Stripe Identity), payout account connected (Stripe Connect Express)
- [ ] 5 recurring monthly products created; product ID copied for each
- [ ] Organization Access Token created with `checkouts:write` + `customer_sessions:write`
- [ ] 5 webhook endpoints created (`/billing/webhook/` on each service), secrets copied
- [ ] Env vars added on all 5 Render services and redeployed
- [ ] Sandbox test purchase passed, then production test purchase passed
- [ ] Cancel → revoked flow verified; account returns to Free

# 👑 PREMORA

**Premium Experience, Without Limits.**

PREMORA is a Telegram digital marketplace: a bot plus a **Telegram Mini App** shop. It sells Telegram
Premium, Telegram Stars and Telegram Gifts, priced in **Uzbek so'm (UZS)** and paid from an in-app
wallet that is topped up by Click QR, card transfer, Payme or Click. It works together with the owner's **Birthday** bot:
that bot sends users to PREMORA through a deep link, and PREMORA reports the users, purchases, revenue
and conversion it brings in. More sources can be added later from the admin panel.

- Python 3.12 · aiogram 3 · async SQLAlchemy 2 · PostgreSQL · Redis · Alembic · aiohttp
- Interface in English, Uzbek and Russian (English by default; each user can switch)
- Docker and Railway ready, with health checks and graceful shutdown

---

## Contents

1. [Features](#features)
2. [Architecture](#architecture)
3. [Quick start (Docker)](#quick-start-docker)
4. [Local development](#local-development)
5. [Configuration](#configuration)
6. [BotFather setup](#botfather-setup)
7. [Mini App and payments](#mini-app-and-payments)
8. [Delivery (fulfillment)](#delivery-fulfillment)
9. [Admin panel](#admin-panel)
10. [Referral sources and partner bots](#referral-sources-and-partner-bots)
11. [Deploying to Railway](#deploying-to-railway)
12. [Tests and quality checks](#tests-and-quality-checks)
13. [Security notes](#security-notes)
14. [Known limitations](#known-limitations)

---

## Features

| Area | What it does |
|---|---|
| Storefront | A React Mini App (`webapp/`) served by the bot at `/app/`: Home, Catalog (Stars / Premium / Gifts), Checkout, Orders, Wallet and Profile, in Uzbek, Russian and English, dark and light. `/start` sends a banner with an **Open the shop** button; the chat menu button opens the same app. |
| Checkout | Pick a package → for myself or as a gift (`@username` + **Tekshirish** check) → promo code → **To'lovga o'tish** → confirmation. The order is paid from the wallet; if the balance is short, the button offers the exact top-up. |
| Payments | Wallet top-ups only: Click QR and card-to-card transfer with a receipt that an admin approves, **Payme** (Merchant API) and **Click** (SHOP API). A top-up is credited only after verified confirmation; amounts and users are never taken from the client. |
| Wallet | Pay from the balance and see the full transaction history (an append-only ledger with the balance after each entry). Admins can adjust a balance with a reason, which is audited. |
| Orders | PENDING → WAITING_FOR_PAYMENT → PAID → PROCESSING → DELIVERED / FAILED, plus CANCELLED and REFUNDED. Every transition goes through one state machine. Unpaid orders expire automatically. |
| Fulfillment | A pluggable provider for each delivery method: automatic Telegram Premium gifts (`giftPremiumSubscription`), automatic Telegram Gifts (`sendGift`), or manual delivery by an operator. |
| Support | Tickets (OPEN / IN_PROGRESS / RESOLVED / CLOSED) that can be linked to an order and accept photos and files. Admins reply from the panel. `/support` and `/paysupport`. |
| Referrals | `?start=source_<bot>[_<campaign>]` with first-touch attribution that is never overwritten. Stats per source: users, buyers, purchases, revenue, conversion and revisits. |
| Ads | Promos are managed in the admin panel (HTML text, photo, button) for each source and language. Partner bots fetch them through an authenticated API. There is no broadcasting and nothing is ever sent to groups. |
| Admin | Stats, users (search, block), products and packages, orders (deliver, fail, retry, refund, notes), transactions, ads, referral sources (API keys), discounts, tickets and runtime settings. Every change is written to the audit log. |
| Ops | Structured JSON logs that redact secrets, flood control (Redis or in-memory), `/health` and `/ready`, polling or webhook mode. |

## Architecture

```
app/
├── main.py              # entrypoint: wiring, polling/webhook, web server, background jobs
├── cli.py               # operator commands (seed, sources, API keys, stats)
├── config.py            # Pydantic settings (env / .env)
├── bootstrap.py         # idempotent reference data + admin mirror
├── database/
│   ├── models/          # 18 tables (SQLAlchemy 2, typed)
│   └── repositories/    # queries only (row locks, SKIP LOCKED, aggregates)
├── services/            # business logic — no aiogram imports except gateways
│   ├── order_service.py, order_state.py, payment_service.py, wallet_service.py
│   ├── fulfillment_service.py, checkout_service.py, referral_service.py, ...
│   └── container.py     # AppContext (process) + Services (per update)
├── fulfillment/         # providers: manual, Telegram Premium gift, Telegram Gift
├── handlers/            # aiogram routers (user flows + admin/ package)
├── keyboards/ filters/ middlewares/ states/ i18n/ utils/
└── web/server.py        # /health, /ready, partner API, webhook endpoint
integrations/            # drop-in client + example for partner bots
migrations/              # Alembic (async)
tests/                   # pytest, real PostgreSQL
```

How an update flows: `DatabaseMiddleware` opens one session per update, then `ThrottlingMiddleware`,
then `UserContextMiddleware` (registers the user and handles language, block and maintenance), then the
router, then the services. Domain errors (`PremoraError`) become translated messages in the error router.
If a handler fails, its database work is rolled back.

To prevent deadlocks, money-related code always takes row locks in the same order: **user → order →
payment**.

## Quick start (Docker)

```bash
cp .env.example .env        # fill in BOT_TOKEN, BOT_USERNAME, ADMIN_USER_IDS
```

```bash
docker compose up -d --build
```

```bash
docker compose logs -f bot
```

When the container starts, it applies migrations (`alembic upgrade head`) and creates the reference
data: categories and the `birthday` referral source. Example
products are **not** created automatically:

```bash
docker compose exec bot python -m app.cli seed --demo
```

The demo adds the standard *Telegram Premium* (3/6/12 months) and *Telegram Stars* (50–2 500 ⭐) packages,
priced from `STAR_PRICE` like the admin button below.
Review the prices in `/admin → 🛍 Products` before enabling anything.

## Local development

Requirements: Python 3.12+, PostgreSQL 14+, and optionally Redis.

```bash
python -m venv .venv && . .venv/bin/activate
```

```bash
pip install -r requirements-dev.txt
```

```bash
cp .env.example .env   # set DATABASE_URL to your local database
```

```bash
alembic upgrade head
```

```bash
python -m app.cli seed --demo
```

```bash
python -m app.main
```

Without `WEBHOOK_BASE_URL` the bot uses long polling, so it runs on a laptop without a public URL.

## Configuration

Every setting is an environment variable; see [`.env.example`](.env.example). The important ones:

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | ✅ | Token from @BotFather. Never commit it. |
| `BOT_USERNAME` | ✅ | Bot username without `@`, used to build deep links. |
| `ADMIN_USER_IDS` | ✅ | Comma-separated Telegram user IDs allowed to use `/admin`. |
| `DATABASE_URL` | ✅ | PostgreSQL URL. `postgres://` and `postgresql://` are converted to asyncpg automatically. |
| `REDIS_URL` | recommended | FSM storage and shared rate limits. Without it, both are kept in memory. |
| `SUPPORT_USERNAME` | – | Public support contact (it can also be changed in `/admin → ⚙️ Settings`). |
| `WEBHOOK_BASE_URL`, `WEBHOOK_SECRET` | – | Enable webhook mode (`WEBHOOK_SECRET` is checked on every request). |
| `ORDER_EXPIRY_MINUTES` | – | Unpaid orders are cancelled after this many minutes (default 30). |
| `WEBAPP_URL` | ✅ for the shop | Public URL of the Mini App, e.g. `https://premora.up.railway.app/app/`. |
| `WEBAPP_DIST_DIR` | – | Where the built frontend lives (default `webapp/dist`). |
| `INIT_DATA_MAX_AGE_SECONDS` | – | How old a Mini App login (`initData`) may be (default 86400). |
| `PAYME_MERCHANT_ID`, `PAYME_KEY`, `PAYME_TEST_MODE` | – | Payme top-ups (see [Mini App and payments](#mini-app-and-payments)). |
| `CLICK_SERVICE_ID`, `CLICK_MERCHANT_ID`, `CLICK_SECRET_KEY`, `CLICK_MERCHANT_USER_ID` | – | Click top-ups. |
| `STAR_PRICE` | – | What one Star costs you in so'm (default 250); Stars, Premium and Gift prices are built from it. The older name `GIFT_STAR_PRICE` still works. |
| `PRICE_MARKUP_PERCENT` | – | Markup on top of that cost (default 15). The older name `GIFT_MARKUP_PERCENT` still works. |

Runtime switches (`maintenance_mode`, `sales_enabled`, `auto_fulfillment`) are set in
`/admin → ⚙️ Settings` and stored in the database, so changing them needs no restart.

## BotFather setup

1. `/newbot` → copy the token to `BOT_TOKEN` and the username to `BOT_USERNAME`.
2. Payments with Telegram Stars need **no payment provider**: digital goods use `XTR` invoices with an
   empty provider token.
3. Optional: `/setdescription`, `/setabouttext` and `/setuserpic` with the PREMORA branding.
4. Commands are registered automatically at start-up in en/uz/ru (`/start`, `/support`,
   `/paysupport`, `/language`). Admins also get `/admin` in their own chat.

## Mini App and payments

### Mini App

1. Build the frontend once: `cd webapp && npm ci && npm run build` (the Docker image does this for you).
   The bot serves `webapp/dist` at `https://<domain>/app/`. If it was not built, `/app/` answers 503 and
   the bot keeps working.
2. Set `WEBAPP_URL=https://<domain>/app/` and restart. On start-up the bot sets the chat menu button to the
   Mini App; `/start` shows the banner with the **Open the shop** button.
3. In BotFather, `/setdomain` is not needed for Mini Apps opened from buttons, but `/newapp` lets you add a
   direct link (`t.me/<bot>/<app>`) if you want one.

The app authenticates every API call with Telegram `initData` (HMAC-checked on the server, max age
`INIT_DATA_MAX_AGE_SECONDS`). Static assets are cached for a year, `index.html` never. `/app/*` responses
carry a Content-Security-Policy that only allows framing by `*.telegram.org`.

### Top-up methods

| Method | Setup | How it is confirmed |
|---|---|---|
| Card-to-card | `/admin → Settings → 💳 Top-up cards` (card label, number, holder) and `↕️ Limits` | The customer uploads a receipt; an admin taps **Approve** or **Reject** in the bot. |
| Click QR | `/admin → Settings → 🔳 Click QR`: paste the link from your Click QR (`https://indoor.click.uz/pay?id=…`) or just its id | The customer pays in the Click app and uploads the Click receipt; an admin finds the payment in Click Business and taps **Approve**. |
| Payme | `PAYME_MERCHANT_ID`, `PAYME_KEY` (`PAYME_TEST_MODE=true` for the sandbox). Webhook: `https://<domain>/payments/payme` | Payme's `PerformTransaction` (Basic auth, constant-time check). Cancelling after perform refunds the wallet. |
| Click | `CLICK_SERVICE_ID`, `CLICK_MERCHANT_ID`, `CLICK_SECRET_KEY`, `CLICK_MERCHANT_USER_ID`. Prepare URL: `https://<domain>/payments/click/prepare`, Complete URL: `https://<domain>/payments/click/complete` | Click's `complete` call with a valid MD5 `sign_string`. |

`/admin → Settings → 💳 Payment methods` shows which methods are on, which variables each one is still
missing (names only, never values) and the exact Prepare/Complete/Endpoint URLs to give Click and Payme.
A method appears in the app only when it is configured. Webhook routes are registered only when their
credentials are set. A top-up credits the wallet exactly once, whatever the provider retries.

**Click QR in detail.** Click sends no callback for QR payments, so an admin confirms each one.
- **Unique amounts:** every open Click QR top-up has its own amount. Two customers asking for 50 000 at
  the same time pay 50 000 and 50 001 so'm, and the admin's receipt message says exactly which amount to
  look for in Click Business. The customer is shown that exact amount and gets all of it.
- **One receipt, one credit:** a receipt image already sent for another top-up is refused.
- **Deadline:** like card transfers, the top-up must be paid and its receipt uploaded within
  `card_transfer_ttl_min` (120 minutes by default); an unpaid one is cancelled.

### Policy and delivery notes

- **C1 — Telegram policy risk.** Telegram's rules say digital goods sold inside a bot or Mini App should be
  paid with Telegram Stars. PREMORA takes so'm through card transfer, Payme and Click. The owner has
  accepted this risk; Telegram may restrict a bot that breaks its rules.
- **C2 — Stars are delivered manually.** The Bot API has no method to send Stars to a user, so Stars orders
  always go to the manual queue: an operator sends them (for example via Fragment) and taps
  **Mark delivered**.
- Old Telegram Stars payments made before the Mini App still reconcile: refunds reported by Telegram
  (`refunded_payment`) are handled, and `/paysupport` stays available.

## Delivery (fulfillment)

| Delivery method | How it works |
|---|---|
| `TELEGRAM_PREMIUM_GIFT` | Automatic via `giftPremiumSubscription` (3/6/12 months = 1000/1500/2500 Stars, paid from the **bot's** Stars balance). |
| `TELEGRAM_GIFT` | Automatic via `sendGift`. Press `/admin → Products → 🎁 Sync` once to put the gifts from `getAvailableGifts` on sale; see below. |
| `MANUAL` | The order stays in `PROCESSING`, admins are notified, and an operator delivers it and taps **Mark delivered**. |

Automatic delivery runs only when **auto_fulfillment** is ON in Settings. Otherwise every order
goes to the manual queue. An order becomes `DELIVERED` only after the Telegram API confirms the delivery
or an admin marks it, so no delivery is ever faked. Failed deliveries move to `FAILED` with the reason,
and can be retried or refunded.

**Catalog prices.** Stars, Premium and Gifts are all priced the same way: Stars × `STAR_PRICE` ×
(100 + `PRICE_MARKUP_PERCENT`)%, rounded up to 100 so'm. With the defaults: 15 ⭐ gift — 4 400, 100 ⭐ —
28 800, Premium 3/6/12 months (1000/1500/2500 ⭐) — 287 500 / 431 300 / 718 800 so'm. You can change any
price in the admin panel; the bot only ever raises a price that is below what the item costs in Stars.

**Telegram Stars and Premium.** Open `/admin → Products → Telegram Stars` (or `Telegram Premium`) and press
**🔄 Add standard packages**: the 50/100/250/500/1 000/2 500 ⭐ and 3/6/12-month packages are created (missing
ones only, nothing is duplicated). Stars are delivered by an operator (`MANUAL`) because the Bot API cannot
send Stars; Premium is gifted automatically. Every 6 hours the bot checks these prices against their Stars
cost, raises any that fell below it and tells admins. It never re-adds a package you deleted.

**Telegram Gifts.** One press of `/admin → Products → 🎁 Sync` puts every gift the bot can send on sale.
- **Price:** as above (a 15 ⭐ gift is 4 400 so'm with the defaults).
- **Kept up to date:** every 6 hours the bot re-reads Telegram's list. New gifts go on sale and admins
  get a message; sold-out, Premium-only or over-the-limit gifts are hidden.
- **Pictures:** the Mini App shows Telegram's own picture of each gift (proxied by the bot, cached).

**Keeping the bot's Stars balance funded.** Premium and gift delivery spend the bot's own Stars.
- **Funding:** `/admin → ⚙️ Settings → ⭐ Bot Stars balance` shows the balance and how many 3/6/12-month gifts
  it covers. Pick an amount: the bot sends you a Stars invoice, and what you pay goes to the bot's balance.
  This invoice is the only Stars payment the bot accepts.
- **Waiting orders:** an order that failed only because the balance was too low waits. It is delivered
  automatically right after a funding payment, or by the 10-minute background check once the balance
  covers it. The customer is never told it failed.
- **Low-balance alert:** while automatic delivery is ON, admins get one alert each time the balance drops
  below 2 500 ⭐ (one 12-month gift).
- **Gift recipients:** Premium and gifts can be sent automatically only to a Telegram user whose id the bot knows
  (the buyer, or a recipient who has used the bot). Gifts to other usernames go to the manual queue.

## Admin panel

Send `/admin` from an account listed in `ADMIN_USER_IDS`. Access is checked on every update. The
`admin_users` table only mirrors that list for reference. The panel has these sections:

- 📊 Statistics: users, new users today and this week, revenue, orders by status.
- 👥 Users: search by ID or username, view a profile, block or unblock, see a user's orders.
- 🛍 Products: categories, a product wizard, packages (price, stock, on/off), Telegram Gifts sync.
- 📦 Orders: filters, search, deliver, fail with a reason, retry, refund, internal notes.
- 💳 Transactions: the ledger, top-ups, and refunding a top-up.
- 📢 Advertisements: promos per source and language, with a preview.
- 🔗 Referral Sources: stats, deep links, campaigns, API keys, an integration snippet.
- 🎟 Discounts: percent or fixed codes with limits.
- 🎫 Support Tickets: reply to customers and change ticket status.
- ⚙️ Settings: maintenance mode, sales on/off, auto-fulfillment, support contact, and the bot's
  Stars balance.

## Referral sources and partner bots

See [`integrations/README.md`](integrations/README.md). In short:

```bash
python -m app.cli links                 # deep links for every source
```

```bash
python -m app.cli api-key birthday      # partner API key (shown once)
```

```bash
python -m app.cli stats                 # users / buyers / orders / revenue / conversion
```

A partner bot either uses the plain link `https://t.me/<BOT_USERNAME>?start=source_birthday`, or
copies [`integrations/premora_promo.py`](integrations/premora_promo.py). That client fetches the
admin-managed promo, sends it only in private chats, and caps how often each user sees it.

## Deploying to Railway

1. Create a project from this repository and set the service **Root Directory** to `premora`.
   Railway then builds the `Dockerfile` (see `railway.toml`).
2. Add the **PostgreSQL** and **Redis** plugins, then reference their URLs as `DATABASE_URL` and
   `REDIS_URL`.
3. Set `BOT_TOKEN`, `BOT_USERNAME`, `ADMIN_USER_IDS` and `SUPPORT_USERNAME`.
4. Optional webhook mode: generate a domain and set `WEBHOOK_BASE_URL=https://<domain>` plus a random
   `WEBHOOK_SECRET`.
5. Deploy. Migrations and seeding run at start-up, and the health check is `/health`.

Run **exactly one replica**: polling and the order-expiry job must not run twice.

## Tests and quality checks

The tests use a real PostgreSQL database, because they rely on row locks, `ON CONFLICT` and JSONB:

```bash
createdb premora_test
```

```bash
TEST_DATABASE_URL=postgresql://user:pass@localhost/premora_test pytest
```

```bash
ruff check app tests integrations && mypy
```

The Mini App has its own unit tests (Vitest), run from `webapp/`:

```bash
npm test
```

The tests cover:
- registration and language choice; referral parsing and first-touch attribution;
- campaigns, unknown or disabled sources, and partner API keys;
- the order snapshot, double-tap protection, limits, expiry, and the state machine;
- invoices, pre-checkout, successful, duplicate and unmatched payments, and failed refunds;
- wallet top-up and payment, refunds and `refunded_payment` reconciliation, discounts and stock;
- support tickets, manual fulfillment, and the admin filter;
- the partner API and SDK;
- end-to-end `/start`, a catalog callback, and `/admin` access through the real dispatcher.

## Security notes

- Secrets are read from the environment only. Logs redact bot tokens and sensitive keys.
- Admin access is checked on every update. Every admin action is recorded in `audit_logs`.
- Callback data is parsed into typed `CallbackData`. Users can only see and act on their own orders
  and tickets.
- Partner API keys are stored as SHA-256 hashes and shown once. Each key is rate limited.
- No card data of customers is ever handled. Only the shop's own receiving cards (number and holder) are
  stored, to show to customers. Payme and Click keys stay in the environment and are never logged.
- Orders are paid from the wallet only; the wallet is credited only by an approved receipt or a verified
  Payme/Click callback. The client never sends amounts that the server trusts.
- PREMORA never sends unsolicited messages to groups or channels.

## Known limitations

- **Telegram Stars cannot be sent to a user through the Bot API.** Stars products therefore use manual
  delivery: an operator delivers them (for example via Fragment) and then marks the order delivered.
  The demo Stars product is created **hidden** for this reason.
- Automatic Premium and Gift delivery spends the **bot's own Stars balance**. Keep it funded; the
  balance is shown in Settings, and a failed delivery for lack of balance moves the order to `FAILED`.
- Telegram's rules require digital goods inside Telegram to be paid with Stars; PREMORA's so'm payments
  break that rule (see **C1** above). Check the current Telegram terms for reselling Premium in your region.
- The partner API rate limiter and the promo frequency cap are per process. That is fine for one
  instance; use Redis-backed limits if you scale out.

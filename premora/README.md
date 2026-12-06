# 👑 PREMORA

**Premium Experience, Without Limits.**

PREMORA is a Telegram digital marketplace bot. It sells Telegram Premium, Telegram Stars, Telegram Gifts and
other digital products for **Telegram Stars (XTR)**. It works together with the owner's **Birthday** bot:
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
7. [Payments with Telegram Stars](#payments-with-telegram-stars)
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
| Storefront | Main menu with Premium, Stars, Gifts, All Products, My Orders, My Wallet, Support and About. Categories, products and packages all come from the database, and every screen has Back and Main Menu buttons. |
| Checkout | Package → **Buy Now** → confirmation (product, package, quantity, total, payment method, order ID) → **Pay Now** or **Cancel**. Promo codes. Gifting to another `@username`. |
| Payments | Telegram Stars invoices (`XTR`). Pre-checkout validation. Only a `successful_payment` message marks an order paid. Duplicate payments are detected. Payments that match no order are refunded automatically, and refunds are tracked. |
| Wallet | Top up with Stars, pay from the balance, and see the full transaction history (an append-only ledger with the balance after each entry). |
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

The demo adds a *Telegram Premium* product (3/6/12 months) and a hidden *Telegram Stars* product.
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
| `WALLET_TOPUP_OPTIONS` | – | Allowed top-up amounts in Stars, e.g. `50,100,250,500,1000`. |
| `GIFT_MARKUP_PERCENT` | – | Markup applied when syncing Telegram Gifts into the catalog. |

Runtime switches (`maintenance_mode`, `sales_enabled`, `auto_fulfillment`) are set in
`/admin → ⚙️ Settings` and stored in the database, so changing them needs no restart.

## BotFather setup

1. `/newbot` → copy the token to `BOT_TOKEN` and the username to `BOT_USERNAME`.
2. Payments with Telegram Stars need **no payment provider**: digital goods use `XTR` invoices with an
   empty provider token.
3. Optional: `/setdescription`, `/setabouttext` and `/setuserpic` with the PREMORA branding.
4. Commands are registered automatically at start-up in en/uz/ru (`/start`, `/support`,
   `/paysupport`, `/language`). Admins also get `/admin` in their own chat.

## Payments with Telegram Stars

1. **Pay Now** creates (or reuses) a `PENDING` payment and sends an invoice whose payload is the
   payment's public ID. The order moves to `WAITING_FOR_PAYMENT`.
2. `pre_checkout_query` is checked read-only and always answered within Telegram's 10-second limit.
   It checks the payment owner, currency, amount, order state and expiry, and product availability.
3. `successful_payment` is the **only** proof of payment. It is booked idempotently: the
   `telegram_payment_charge_id` is unique, and it is checked again after the rows are locked.
4. If a charge cannot be matched (unknown payload, cancelled order, changed amount), the Stars are
   **refunded automatically** with `refundStarPayment`. If the refund fails, the amount is credited to
   the user's wallet. The money is never silently kept.
5. Admin refunds go back to Stars (for Stars payments) or to the wallet (for wallet payments). Refunds
   that Telegram reports itself (`refunded_payment`) are reconciled.

Applying a promo code or changing the recipient cancels any pending invoice, so a stale price can never
be paid.

Every movement is written to the `transactions` ledger with `wallet_delta` and `balance_after`.

## Delivery (fulfillment)

| Delivery method | How it works |
|---|---|
| `TELEGRAM_PREMIUM_GIFT` | Automatic via `giftPremiumSubscription` (3/6/12 months = 1000/1500/2500 Stars, paid from the **bot's** Stars balance). |
| `TELEGRAM_GIFT` | Automatic via `sendGift`. Use `/admin → Products → 🎁 Sync` to import the gifts from `getAvailableGifts` with your markup. |
| `MANUAL` | The order stays in `PROCESSING`, admins are notified, and an operator delivers it and taps **Mark delivered**. |

Automatic delivery runs only when **auto_fulfillment** is ON in Settings. Otherwise every order
goes to the manual queue. An order becomes `DELIVERED` only after the Telegram API confirms the delivery
or an admin marks it, so no delivery is ever faked. Failed deliveries move to `FAILED` with the reason,
and can be retried or refunded.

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
- No card data is ever handled: payments are Telegram Stars only.
- PREMORA never sends unsolicited messages to groups or channels.

## Known limitations

- **Telegram Stars cannot be sent to a user through the Bot API.** Stars products therefore use manual
  delivery: an operator delivers them (for example via Fragment) and then marks the order delivered.
  The demo Stars product is created **hidden** for this reason.
- Automatic Premium and Gift delivery spends the **bot's own Stars balance**. Keep it funded; the
  balance is shown in Settings, and a failed delivery for lack of balance moves the order to `FAILED`.
- Telegram's rules require digital goods and services inside Telegram to be paid with Stars. PREMORA
  follows that rule. Check the current Telegram terms for reselling Premium in your region.
- The partner API rate limiter and the promo frequency cap are per process. That is fine for one
  instance; use Redis-backed limits if you scale out.

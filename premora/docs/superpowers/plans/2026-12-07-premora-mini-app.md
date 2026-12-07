# PREMORA Mini App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Telegram Mini App where users top up a so'm wallet (card transfer with admin approval; Payme/Click when keys exist) and buy Telegram Stars / Premium / Gifts for themselves or any `@username`.

**Architecture:** A React + Vite + TS SPA lives in `premora/webapp/` and is built into `webapp/dist`. The existing aiohttp server (`app/web/server.py`) serves it at `/app/`, plus a JSON API at `/api/app/*` (authenticated by Telegram `initData`) and payment webhooks at `/payments/*`. Money logic stays in services: new `PurchaseService` and `TopupService` reuse `OrderService`, `PaymentService.pay_with_wallet`, `WalletService` and `CheckoutService`. The in-bot shop menus and the Stars invoice flow are removed. The bot keeps /start (banner + WebApp button), support, language, admin and notifications.

**Tech Stack:** Python 3.12, aiogram 3.34, aiohttp (via aiogram), SQLAlchemy 2 async, Alembic, PostgreSQL, pytest + `aiohttp.test_utils`; Node 20/22, React 18.3, Vite 5.4, TypeScript 5.6, lucide-react, @fontsource/manrope, Playwright (preinstalled) for screenshots.

**Spec:** `premora/docs/superpowers/specs/2026-12-07-premora-mini-app-design.md`

All paths below are relative to `premora/`. Run Python commands from `premora/` with the venv `/tmp/claude-0/s/178396518315/scratchpad/venv` and `TEST_DATABASE_URL=postgresql://premora:premora@localhost/premora_test`.

## Global Constraints

- Shop currency `UZS`, whole so'm, no tiyin in the DB. Payme converts to tiyin (`×100`) at the edge only.
- `topup_min` default **5 000**, `topup_max` default **10 000 000**, `card_transfer_ttl_min` default **120**.
- Top-up presets: **20 000 / 50 000 / 100 000 / 200 000 / 500 000**.
- initData max age **24 h** (86 400 s). API rate limit **60/min per user**, write endpoints **10/min**.
- Receipt upload: image only (jpeg/png/webp, checked by magic bytes), **≤ 10 MB**, never written to disk.
- Gzipped JS bundle **≤ 120 KB**.
- Username regex `^[A-Za-z][A-Za-z0-9_]{3,31}$`. Accept `@name` and `t.me/name`.
- At most **1** open card top-up per user.
- No tezPIN assets, no card-brand logos (text chips only), no external font CDN.
- Never trust a client-sent amount, price or user id. The server computes everything.
- Secrets (`BOT_TOKEN`, `PAYME_KEY`, `CLICK_SECRET_KEY`) never in the repo, logs or API responses.
- UI copy: uz primary, ru and en complete. The bot opens the app from @stars_uzsbot.
- Every money change goes through `WalletService` and writes a `transactions` row.
- Commit messages end with the two attribution lines from the session (Co-Authored-By / Claude-Session).

## Review Focus

1. **Double tap / network retry on "To'lovga o'tish".** The same `idempotency_key` must return the same order and debit once. Test in Task 5: `test_purchase_idempotent`.
2. **Two purchases racing for the last so'm.** Exactly one succeeds and the balance never goes negative. Test in Task 5: `test_purchase_concurrent_last_money`.
3. **Admin taps "Tasdiqlash" twice, or two admins approve at once.** Exactly one credit. Test in Task 7: `test_approve_twice_credits_once`.
4. **Payme sends `PerformTransaction` again after success** (their retry). Return the same state and credit once. Test in Task 8: `test_payme_perform_is_idempotent`.
5. **initData copied from another bot, or replayed after 24 h.** 401. Test in Task 2: `test_rejects_foreign_bot_signature`, `test_rejects_stale_auth_date`.

---

### Task 1: UZS currency, payment columns, migration 0002, money formatting

**Files:**
- Modify: `app/config.py` (constants and new settings)
- Modify: `app/database/models/enums.py`, `app/database/models/payment.py`, `catalog.py`, `order.py` (currency defaults)
- Create: `migrations/versions/0002_uzs_wallet.py`
- Modify: `app/utils/text.py`, and every `stars(` call site listed by `grep -rln "stars(" app`
- Modify: `app/cli.py` (demo prices in so'm)
- Modify: `app/services/settings_service.py` (`DEFAULTS`)
- Test: `tests/test_migration_0002.py`, plus the existing suite

**Interfaces:**
- Produces:
  - `app.config.SHOP_CURRENCY = "UZS"`.
  - New `Settings` fields:
    - `webapp_url: str | None = None`;
    - `webapp_dist_dir: str = "webapp/dist"`;
    - `init_data_max_age_seconds: int = 86400`;
    - `payme_merchant_id: str | None = None`, `payme_key: SecretStr | None = None`, `payme_test_mode: bool = False`;
    - `click_service_id: int | None = None`, `click_merchant_id: int | None = None`, `click_secret_key: SecretStr | None = None`, `click_merchant_user_id: int | None = None`.
  - `PaymentMethod.CARD_TRANSFER`, `PaymentMethod.PAYME`, `PaymentMethod.CLICK`.
  - New `Payment` columns, all nullable:
    - `provider: str | None` (String 16);
    - `provider_tx_id: str | None` (String 64), with unique constraint `uq_payments_provider_tx` on `(provider, provider_tx_id)`;
    - `provider_data: dict` (JSONB, server_default `'{}'`, not null);
    - `receipt_file_id: str | None` (String 256);
    - `reviewed_by: int | None` (BigInteger);
    - `reviewed_at`, `expires_at` (DateTime tz);
    - `cancel_reason: str | None` (String 255).
  - `money(amount: int) -> str` in `app/utils/text.py`. It returns `"10 250 so'm"`: thin grouping by a regular space, then the suffix `so'm`.
  - `DEFAULTS` gains:
    - `"topup_cards": []`;
    - `"topup_min": 5000`, `"topup_max": 10_000_000`, `"card_transfer_ttl_min": 120`;
    - `"welcome_banner": None`.
  - Alembic revision id `0002_uzs_wallet`, down_revision `0001_initial`.

- [ ] **Step 1: Write the failing tests**

`tests/test_migration_0002.py`:
- Use a throwaway database `premora_migcheck`. Drop and create it with asyncpg against the `postgres` maintenance DB.
- Run `alembic upgrade 0001_initial` via `alembic.command` with `config.attributes["database_url"]`.

```python
def test_money_format():
    assert money(10250) == "10 250 so'm"
    assert money(0) == "0 so'm"

async def test_upgrade_sets_uzs_defaults_and_deactivates_xtr(migdb):
    # migdb at 0001 with one XTR product (is_active true)
    await upgrade(migdb, "0002_uzs_wallet")
    assert await scalar(migdb, "select is_active from products") is False
    assert await scalar(migdb, "select column_default from information_schema.columns "
                               "where table_name='orders' and column_name='currency'") == "'UZS'::character varying"

async def test_upgrade_refuses_when_wallet_has_stars(migdb):
    # migdb at 0001 with a user balance=10
    with pytest.raises(Exception, match="Stars wallet balances"):
        await upgrade(migdb, "0002_uzs_wallet")

async def test_downgrade_roundtrip(migdb):
    await upgrade(migdb, "0002_uzs_wallet"); await downgrade(migdb, "0001_initial")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_migration_0002.py -v`
Expected: FAIL (`money` import error, revision `0002_uzs_wallet` not found).

- [ ] **Step 3: Implement the config, enums, columns, `money()`, defaults and migration**

Migration upgrade order:
1. Guard: if `select count(*) from users where balance > 0` or `select count(*) from orders where currency='XTR' and status in ('PENDING','WAITING_FOR_PAYMENT','PAID','PROCESSING')` is non-zero, raise `RuntimeError("Refusing to switch to UZS: Stars wallet balances or open Stars orders exist (users=…, orders=…). Refund them first.")`.
2. Set the `server_default` of `currency` to `'UZS'` on products, product_variants, orders, payments and transactions.
3. Run `update products set is_active=false where currency='XTR'` and `update product_variants set is_active=false where currency='XTR'`.
4. Add the payment columns and the unique constraint.

Downgrade reverses steps 4 and 2. It does not reactivate products.

Replace `stars(` with `money(` at every call site except `app/handlers/payments.py` (Task 10 deletes it). Keep `stars()` for Stars quantities.

Demo seed prices (UZS), all marked `# demo — review before selling`:
- Premium 3/6/12 months = **239 000 / 319 000 / 549 000**;
- Stars 50/100/250/500/1000 = **13 000 / 25 000 / 62 000 / 122 000 / 240 000**.

Leave the Stars product visible (`is_active=True`). Delivery is MANUAL.

- [ ] **Step 4: Run the new and existing tests**

Run: `pytest -q`
Expected: all pass. Fix existing tests that asserted `⭐` text by asserting `so'm` instead.

Run: `alembic upgrade head && alembic check` on `premora` DB.
Expected: `No new upgrade operations detected.`

- [ ] **Step 5: Commit** — `git commit -m "Switch shop currency to UZS and add top-up payment columns"`

---

### Task 2: Telegram initData validation

**Files:**
- Create: `app/webapp_api/__init__.py`, `app/webapp_api/auth.py`
- Test: `tests/test_webapp_auth.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True, slots=True) class InitData` with fields:
    - `user: aiogram.types.User`;
    - `auth_date: datetime`;
    - `start_param: str | None`;
    - `query_id: str | None`.
  - `class InitDataError(Exception)`.
  - `def validate_init_data(raw: str, bot_token: str, *, max_age: int = 86400, now: datetime | None = None) -> InitData`. It raises `InitDataError` on a missing hash, bad hash, missing user, or `now - auth_date > max_age`. It also rejects `auth_date` more than 60 s in the future.
  - Test helper `sign_init_data(fields: dict[str, str], bot_token: str) -> str` in `tests/conftest.py` (also used by Tasks 3–9 and the Playwright fixture).

- [ ] **Step 1: Write the failing tests**

```python
def test_accepts_valid(): ...            # user.id == 1001, start_param == "birthday"
def test_rejects_tampered_field(): ...   # change user json after signing -> InitDataError
def test_rejects_foreign_bot_signature(): ...  # signed with "999:OTHER" -> InitDataError
def test_rejects_stale_auth_date(): ...  # auth_date = now - 86401 -> InitDataError
def test_rejects_missing_hash(): ...
```

- [ ] **Step 2: Run** `pytest tests/test_webapp_auth.py -v` — Expected: FAIL (module missing).

- [ ] **Step 3: Implement**

Algorithm:
1. Parse with `urllib.parse.parse_qsl(raw, keep_blank_values=True)` and pop `hash`.
2. `data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs))`.
3. `secret = hmac.new(b"WebAppData", token.encode(), sha256).digest()`.
4. Compare with `hmac.compare_digest(hex, hash)`.
5. Build the user with `User.model_validate_json(pairs["user"])`.

- [ ] **Step 4: Run** `pytest tests/test_webapp_auth.py -v` — Expected: PASS.

- [ ] **Step 5: Commit** — `"Add Telegram Mini App initData validation"`

---

### Task 3: Mini App API foundation: `/me`, `/catalog`, errors, rate limit

**Files:**
- Create: `app/webapp_api/routes.py`, `app/webapp_api/schemas.py`, `app/webapp_api/context.py`
- Modify: `app/web/server.py` (mount routes)
- Modify: `app/i18n/locales/{uz,ru,en}.py` (new error keys)
- Test: `tests/test_webapp_api.py` and an `api` fixture in `tests/conftest.py`

**Interfaces:**
- Consumes: `validate_init_data` and `InitData` (Task 2); `money`, `SHOP_CURRENCY` and the settings (Task 1).
- Produces:
  - `def setup_webapp_api(app: web.Application) -> None`. It registers every `/api/app/*` route and is called from `build_web_app`.
  - `async def api_user(request) -> tuple[InitData, User, Services, Translator]`, an async context helper in `context.py`. It:
    - validates the `Authorization: tma <initData>` header (401 `unauthorized`);
    - opens a session;
    - runs `users.get_or_create(init.user)` + `touch`;
    - attributes `start_param` via `referrals.attribute` when the user is new;
    - returns 403 `banned` if `user.is_blocked`;
    - applies the rate limit (429 `rate_limited`).
    - Usage: `async with api_user(request, write=False) as (init, user, services, t):`.
  - `def api_error(status: int, code: str, message: str, **extra) -> web.HTTPException`. Its body is `{"error": {"code", "message", **extra}}`.
  - Middleware `domain_errors`. It maps `PremoraError` to 400, with these exceptions:
    - `NotFoundError` → 404;
    - `InsufficientBalanceError` → 402 with `need = amount - balance`.
    - The code is the i18n key without `error.`. The message is translated into the user's language.
  - JSON shapes (`schemas.py` helpers that return `dict`):
    - `me_json(user, settings_values, providers_enabled)` → `{id, first_name, username, language, balance, currency:"UZS", topup:{min,max,presets,methods:[...]}, bot_username}`;
    - `catalog_json(categories)` → `{categories:[{slug, name, emoji, products:[{id, name, description, delivery, variants:[{id, name, quantity, price, popular}]}]}]}`, where `popular` comes from `fulfillment_data.get("popular", False)`.
  - Routes: `GET /api/app/me`, `PATCH /api/app/me` (`{language}`), `GET /api/app/catalog`.

- [ ] **Step 1: Write the failing tests** (aiohttp `TestServer(build_web_app(ctx))` + `TestClient`)

```python
async def test_me_requires_auth(api): r = await api.get("/api/app/me"); assert r.status == 401
async def test_me_creates_user_and_returns_balance(api, auth): body["balance"] == 0; body["currency"] == "UZS"
async def test_me_attributes_start_param(api, auth_with_start_param_birthday): user.referral_source.code == "birthday"
async def test_banned_user_gets_403(api, auth, services): ...
async def test_patch_language(api, auth): -> language "ru"; invalid "xx" -> 400 code "validation"
async def test_catalog_lists_active_variants_only(api, auth, services): inactive variant absent; prices are ints
async def test_rate_limit(api, auth): 61st GET within a minute -> 429
```

- [ ] **Step 2: Run** `pytest tests/test_webapp_api.py -v` — Expected: FAIL.

- [ ] **Step 3: Implement** the routes and helpers above. Reuse `_RateLimiter` from `server.py` under two new AppKeys (`API_READ_LIMITER` 60/min, `API_WRITE_LIMITER` 10/min), keyed by user id.

- [ ] **Step 4: Run** `pytest tests/test_webapp_api.py -v` — Expected: PASS.

- [ ] **Step 5: Commit** — `"Add Mini App API foundation (auth, me, catalog)"`

---

### Task 4: Recipient check and avatar proxy

**Files:**
- Create: `app/services/username_service.py`
- Modify: `app/webapp_api/routes.py`
- Test: `tests/test_recipient.py`

**Interfaces:**
- Produces:
  - `class RecipientStatus(StrEnum)`: `VERIFIED = "verified"`, `UNVERIFIED = "unverified"`, `INVALID = "invalid"`.
  - `@dataclass(slots=True) class RecipientCheck` with fields `status: RecipientStatus`, `username: str | None`, `user_id: int | None`, `display_name: str | None`.
  - `def clean_username(raw: str) -> str | None`. It strips spaces and a leading `@`, accepts `t.me/x`, `https://t.me/x` and `telegram.me/x`, and applies the regex from Global Constraints. Note: this is stricter than the existing `normalize_username`; keep that one unchanged.
  - `class UsernameService(session)` with `async def check(raw: str) -> RecipientCheck`. The lookup is case-insensitive (`func.lower(User.username)`).
  - `POST /api/app/recipient/check` `{username}` → `{status, username, display_name, has_avatar}`. Write-limited.
  - `GET /api/app/recipient/avatar?username=x`. It streams the first profile photo (smallest size ≥ 160 px) via `bot.get_user_profile_photos` + `bot.download(file_id)`. It returns 404 when there is none, and `Cache-Control: private, max-age=3600`. It never exposes the file URL (which contains the token).

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("raw,expected", [("@Alice_1","Alice_1"),("t.me/alice_x","alice_x"),
    ("https://t.me/bobby","bobby"),("ab","None"),("1abc","None"),("a"*33,"None")])
def test_clean_username(raw, expected): ...
async def test_check_verified_case_insensitive(services): register(username="Alice") -> check("@alice").status == VERIFIED, user_id == 1001
async def test_check_unverified(services): check("nobody_here").status == UNVERIFIED and user_id is None
async def test_check_invalid(services): check("x!").status == INVALID
async def test_avatar_404_without_photos(api, auth, bot_session): ...
```

- [ ] **Step 2: Run** — Expected: FAIL. **Step 3: Implement.** **Step 4: Run** — Expected: PASS.

- [ ] **Step 5: Commit** — `"Add recipient username check for gifts"`

---

### Task 5: Quote and purchase from the wallet

**Files:**
- Create: `app/services/purchase_service.py`
- Modify: `app/services/container.py` (`Services.purchase`), `app/webapp_api/routes.py`, `app/webapp_api/schemas.py`
- Modify: `app/services/checkout_service.py` (failed-delivery customer copy, see Step 3)
- Test: `tests/test_purchase.py`

**Interfaces:**
- Consumes: `UsernameService.check` (Task 4); `OrderService.create_order`, `apply_discount`, `set_recipient`; `PaymentService.pay_with_wallet`; `CheckoutService.after_order_paid`; `DiscountService.validate` and `compute_discount`.
- Produces:
  - `@dataclass(slots=True) class Quote` with fields `subtotal: int`, `discount: int`, `total: int`, `promo_ok: bool | None`, `promo_error: str | None` (an i18n key).
  - `PurchaseService(session, *, orders: OrderService, payments: PaymentService)`:
    - `async def quote(user_id: int, variant_id: int, promo_code: str | None) -> Quote`. It reads only and never raises for a bad promo: it fills `promo_error` instead.
    - `async def buy(user_id: int, variant_id: int, *, recipient_username: str | None, promo_code: str | None, idempotency_key: str) -> Order`.
  - `buy` steps:
    1. If an order with `idempotency_key == f"app:{user_id}:{key}"` exists, return it. The key must be 8–64 chars `[A-Za-z0-9_-]`, otherwise `ValidationError`.
    2. Otherwise `create_order` → overwrite `order.idempotency_key` with the app key and commit.
    3. Apply the recipient: `None` means self. Otherwise run `UsernameService.check`:
       - INVALID → `ValidationError(i18n_key="error.bad_username")`;
       - VERIFIED → `recipient_user_id` = the found id, and `delivery_method` = the product's method (auto allowed);
       - UNVERIFIED → existing `set_recipient(username)` (manual).
    4. Apply the promo (`DiscountError` propagates → 400).
    5. `pay_with_wallet` (`InsufficientBalanceError` → 402, and the order stays PENDING and reusable).
  - Routes:
    - `POST /api/app/quote` `{variant_id, promo_code?}` → `{subtotal, discount, total, promo:{ok, error_code?, message?}}`;
    - `POST /api/app/orders` `{variant_id, recipient_username?, promo_code?, idempotency_key}` → `order_json`. After the response is prepared it schedules `checkout.after_order_paid(order, user, auto_enabled=settings["auto_fulfillment"])` in a fresh session via `asyncio.create_task`, so delivery latency never blocks the UI;
    - `GET /api/app/orders?group=active|completed|cancelled&page=0` → `{orders:[order_json], has_more}`;
    - `GET /api/app/orders/{public_id}`.
  - `order_json(order)` returns `{id: public_id, status, product, variant, quantity, total, discount, recipient: "@x" | null (null = self), created_at, paid_at, delivered_at}`. The customer-facing `status` maps `PAID|PROCESSING|FAILED → "processing"`, `DELIVERED → "delivered"`, `PENDING|WAITING_FOR_PAYMENT → "pending"`, `CANCELLED → "cancelled"`, `REFUNDED → "refunded"`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_quote_with_percent_promo(services): price 10250, 2% -> discount 205, total 10045
async def test_quote_bad_promo_does_not_raise(services): promo_ok False, promo_error "error.discount_invalid"
async def test_purchase_debits_wallet_and_marks_paid(services): balance 20000 -> 9750; order PAID; ledger PURCHASE wallet_delta -10250
async def test_purchase_insufficient_returns_402(api, auth): body["error"]["code"]=="insufficient_balance", body["error"]["need"]==10250-balance
async def test_purchase_idempotent(services): buy twice same key -> same public_id, one PURCHASE row
async def test_purchase_concurrent_last_money(session_factory, ctx): balance 10250, two buys of 10250 in parallel (different keys) -> exactly one PAID, balance 0, no negative
async def test_gift_to_verified_keeps_auto_delivery(services): recipient registered -> recipient_user_id set, delivery_method TELEGRAM_PREMIUM_GIFT
async def test_gift_to_unverified_is_manual(services): -> recipient_user_id None, delivery_method MANUAL
async def test_gift_invalid_username_400(api, auth)
async def test_orders_list_maps_failed_to_processing(api, auth, services)
```

- [ ] **Step 2: Run** `pytest tests/test_purchase.py -v` — Expected: FAIL.

- [ ] **Step 3: Implement** the service and routes.

In `CheckoutService.run_fulfillment`, for `FulfillmentStatus.FAILED` send the customer `fulfillment.manual` (not `fulfillment.failed`). Admins still get the failure notice with `order_admin_kb`. This is spec §6.5: the customer sees "processing".

- [ ] **Step 4: Run** `pytest -q` — Expected: all PASS.

- [ ] **Step 5: Commit** — `"Add wallet purchase API with gifting and promo quotes"`

---

### Task 6: Top-up core and card transfer (user side)

**Files:**
- Create: `app/services/topup_service.py`, `app/payments/__init__.py`, `app/payments/card_transfer.py`
- Modify: `app/services/container.py` (`Services.topups`), `app/webapp_api/routes.py`, `app/tasks.py`, `app/main.py` (start the expiry loop)
- Test: `tests/test_topups.py`

**Interfaces:**
- Produces:
  - `@dataclass(slots=True) class TopupInstructions` with fields:
    - `kind: Literal["card", "redirect"]`;
    - `cards: list[dict[str, str]]` (each `{label, number, holder}`);
    - `url: str | None`;
    - `expires_at: datetime | None`.
  - `class TopupProvider(Protocol)`:
    - `method: PaymentMethod`;
    - `def enabled(self, values: dict[str, Any]) -> bool`;
    - `async def start(self, payment: Payment) -> TopupInstructions`.
  - `CardTransferProvider(settings_values: dict)`. It is enabled iff `topup_cards` is non-empty.
  - `TopupService(session, ctx: AppContext)`:
    - `providers() -> dict[PaymentMethod, TopupProvider]`. It holds the card provider plus Payme/Click (Tasks 8–9) once they exist.
    - `async def create(user_id: int, amount: int, method: PaymentMethod) -> tuple[Payment, TopupInstructions]`:
      - validates min/max (`ValidationError(i18n_key="error.topup_amount", min=…, max=…)`);
      - checks the method is enabled (`ValidationError(i18n_key="error.topup_method")`);
      - for card: max one open (PENDING, not expired) card top-up per user; if one exists, return the existing one instead of creating;
      - sets `expires_at = now + card_transfer_ttl_min` for card and `+12 h` for Payme/Click.
    - `async def attach_receipt(public_id: str, user_id: int, file_id: str) -> Payment`. It works only on PENDING, unexpired, method CARD_TRANSFER payments; a second upload replaces the file.
    - `async def cancel_by_user(public_id: str, user_id: int) -> Payment`. It works only while PENDING and no receipt.
    - `async def credit(payment_id: int, amount: int, *, actor_id: int | None, provider_tx_id: str | None = None) -> bool`:
      - locks the payment and then the user row;
      - returns `False` if not PENDING;
      - otherwise sets `SUCCEEDED`, `paid_at`, `amount` (the approved amount, may differ for card), `reviewed_by` and `reviewed_at`;
      - calls `WalletService.credit(type=TOPUP, payment_id=…)`;
      - commits, then notifies the user via `ctx.notifier.to_user` with `topup.credited`;
      - returns `True`.
    - `async def reject(payment_id: int, *, actor_id: int, reason: str) -> bool`. It cancels, sets `cancel_reason`, and notifies with `topup.rejected`.
    - `async def expire_stale() -> list[Payment]`. It cancels PENDING top-ups past `expires_at` **without** a receipt.
  - Routes:
    - `POST /api/app/topups` `{amount, method}` → `{id, amount, method, status, expires_at, instructions}`;
    - `GET /api/app/topups/{id}`;
    - `POST /api/app/topups/{id}/receipt` (multipart field `file`);
    - `POST /api/app/topups/{id}/cancel`.
  - The topup status for the client is `"pending" | "review" | "succeeded" | "cancelled"`, where `review` = PENDING with a receipt.
  - Receipt upload: read at most 10 MB (`request.multipart()`, chunked; 413 beyond). Check the magic bytes (`\xff\xd8\xff`, `\x89PNG`, `RIFF....WEBP`) and return 415 otherwise. Then `bot.send_photo(first_admin, BufferedInputFile)`. Store the returned `photo[-1].file_id`, then send the review message to all admins (Task 7 provides `topup_review_kb`; until then the service calls `ctx.notifier.topup_for_review(payment, user)`, defined in Task 7; implement Tasks 6 and 7 back to back).
  - `topups_expire_loop(ctx, interval=60)` in `app/tasks.py`.
  - `web.Application(client_max_size=11 * 1024 * 1024)` for the receipt route only. Use a sub-app or raise the global limit to 11 MB and enforce 1 MB on JSON bodies in `api_user`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_create_card_topup(services): amount 50000 -> PENDING, method CARD_TRANSFER, instructions.cards == configured
async def test_amount_bounds(services): 4999 and 10_000_001 -> ValidationError
async def test_card_disabled_without_cards(services): -> ValidationError error.topup_method
async def test_reuses_open_card_topup(services): second create returns same public_id
async def test_receipt_rejects_non_image(api, auth): text file -> 415
async def test_receipt_too_large(api, auth): 10MB+1 -> 413
async def test_receipt_sends_photo_to_admins(api, auth, bot_session): SendPhoto recorded; payment.receipt_file_id set; status "review"
async def test_expire_skips_reviewed(services): expired w/o receipt -> CANCELLED; expired with receipt -> stays PENDING
async def test_credit_is_idempotent(services): credit twice -> True then False; balance +50000 once; one TOPUP tx
async def test_user_cannot_read_other_users_topup(api, auth): -> 404
```

- [ ] **Step 2: Run** `pytest tests/test_topups.py -v` — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `pytest -q` — Expected: PASS.
- [ ] **Step 5: Commit** — `"Add wallet top-ups with card transfer and receipts"`

---

### Task 7: Admin review of top-ups, card settings, manual balance adjustment

**Files:**
- Create: `app/handlers/admin/topups.py`
- Modify:
  - `app/handlers/admin/__init__.py` (include the router; dashboard button "💳 Top-ups");
  - `app/handlers/admin/users.py` (balance adjust);
  - `app/handlers/admin/settings.py` (cards, min/max, banner);
  - `app/keyboards/admin.py`, `app/keyboards/callbacks.py`;
  - `app/services/notification_service.py`;
  - `app/states/`, a new FSM `TopupReviewForm.amount` / `.reason`, `CardForm.number/holder/label`, `BalanceForm.amount/reason`.
- Test: `tests/test_admin_topups.py` (dispatcher e2e like `test_support_admin.py`)

**Interfaces:**
- Consumes: `TopupService.credit`, `reject` (Task 6).
- Produces:
  - `TopupCB(CallbackData, prefix="tu")` with fields `action: Literal["ok","amt","no","list"]` and `id: int`.
  - `NotificationService.topup_for_review(payment: Payment, user: User) -> None`. It sends the photo `payment.receipt_file_id` to each admin with the caption `"💳 Top-up <code>{public_id}</code>\n👤 {name} (<code>{id}</code>)\n💰 {money(amount)}\n⏱ {created}"` and `topup_review_kb(payment)`. The keyboard has ✅ Tasdiqlash · ✏️ Boshqa summa · ❌ Rad etish.
  - On ✅, the caption is edited to append `✅ by {admin}`. A second tap (or another admin's tap) answers `"Already processed"` via `callback.answer`, because `credit` returned False.
  - ✏️ → FSM asks for the amount (`int`, 1…topup_max) → `credit(amount=…)`.
  - ❌ → FSM asks for the reason (≤200 chars) → `reject`.
  - Settings screen "💳 Kartalar": list, add (label, number digits only 16, holder), delete. Also edit `topup_min`, `topup_max` and the banner (send a photo → store its `file_id` in `welcome_banner`).
  - User card: "💰 Balansni tuzatish" → signed int and a required reason → `WalletService.credit`/`debit` with `type=ADJUSTMENT, actor_type=ADMIN`, plus an `AuditService.record("wallet.adjust")`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_approve_credits_and_edits_caption(dispatcher, ...): balance +amount; SendMessage to user contains "50 000 so'm"
async def test_approve_twice_credits_once(...): second callback -> answer "Already processed"; one TOPUP tx
async def test_approve_with_other_amount(...): amount 45000 -> balance +45000, payment.amount 45000
async def test_reject_with_reason(...): CANCELLED, cancel_reason stored, user notified
async def test_non_admin_cannot_approve(...): callback from non-admin ignored, balance unchanged
async def test_add_card_validates_number(...): "1234" rejected; 16 digits accepted -> settings topup_cards len 1
async def test_balance_adjustment_requires_reason(...)
```

- [ ] **Step 2: Run** — Expected: FAIL. **Step 3: Implement.** **Step 4: Run** `pytest -q` — Expected: PASS.

- [ ] **Step 5: Commit** — `"Add admin top-up review, card settings and balance adjustment"`

---

### Task 8: Payme Merchant API

**Files:**
- Create: `app/payments/payme.py`
- Modify: `app/web/server.py` (route `POST /payments/payme` when keys are set), `TopupService.providers`
- Test: `tests/test_payme.py`

**Interfaces:**
- Consumes: `TopupService.credit` (Task 6), `Payment.provider*` columns (Task 1).
- Produces:
  - `PaymeProvider(settings)`:
    - `enabled()` iff `payme_merchant_id` and `payme_key` are set;
    - `start(payment)` returns a redirect to `"https://checkout.paycom.uz/" + b64(f"m={mid};ac.topup_id={payment.public_id};a={amount*100};c={webapp_url}#/wallet")`. In test mode the host is `checkout.test.paycom.uz`.
  - `async def payme_webhook(request) -> web.Response`. It always returns HTTP 200 JSON-RPC, as Payme requires. Auth: `Authorization: Basic base64("Paycom:" + key)`, otherwise error `-32504`. Methods:

| Method | Behaviour |
|---|---|
| `CheckPerformTransaction` | `account.topup_id` unknown, not PENDING or expired → `-31050`. Amount ≠ `payment.amount*100` → `-31001`. Otherwise `{"allow": true}`. |
| `CreateTransaction` | Same checks. Another Payme id is already bound to this payment and still state 1 → `-31050`. Same id → return the stored `{create_time, transaction, state: 1}`. Payme `time` older than 12 h → `-31008`. Otherwise bind it (`provider="payme"`, `provider_tx_id=params.id`) and store `provider_data={"create_time":ms, "state":1}`. |
| `PerformTransaction` | Unknown id → `-31003`. State 2 → return the stored `perform_time`. State 1 → `credit(...)`, then `state=2`, `perform_time`. Created more than 12 h ago → cancel with reason 4 and `-31008`. |
| `CancelTransaction` | State 1 → state -1 and payment CANCELLED. State 2 → if `user.balance >= amount`, debit via `WalletService.debit(type=REFUND)`, state -2 and `refunded_at`; otherwise `-31007`. Store `cancel_time` and `reason`. Idempotent. |
| `CheckTransaction` | Return `{create_time, perform_time, cancel_time, transaction, state, reason}` from `provider_data`. |
| `GetStatement` | Payme transactions with `create_time` in `[from, to]`, same fields plus `id`, `time`, `amount`, `account`. |

  - Error messages are `{"ru","uz","en"}` dicts. `transaction` = `str(payment.id)`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_payme_bad_auth(api): -> error.code -32504
async def test_payme_full_flow(api, services): Check -> Create -> Perform -> balance +amount; CheckTransaction state 2
async def test_payme_wrong_amount(api): -> -31001
async def test_payme_unknown_account(api): -> -31050
async def test_payme_perform_is_idempotent(api): Perform twice -> same perform_time, one TOPUP tx
async def test_payme_create_other_tx_for_same_topup(api): -> -31050
async def test_payme_cancel_before_perform(api): state -1, payment CANCELLED
async def test_payme_cancel_after_perform_spent(api, services): balance spent -> -31007
async def test_payme_timeout(api, freezer-like now override): create_time older than 12h -> Perform returns -31008
async def test_payme_route_absent_without_keys(api_no_keys): 404
```

Inject `now` through `PaymeProvider(clock=...)` so the timeout test needs no extra library.

- [ ] **Step 2: Run** — Expected: FAIL. **Step 3: Implement.** **Step 4: Run** `pytest -q` — Expected: PASS.

- [ ] **Step 5: Commit** — `"Add Payme merchant top-ups"`

---

### Task 9: Click SHOP API

**Files:**
- Create: `app/payments/click.py`
- Modify: `app/web/server.py` (`POST /payments/click/prepare`, `POST /payments/click/complete`), `TopupService.providers`
- Test: `tests/test_click.py`

**Interfaces:**
- Consumes: `TopupService.credit` (Task 6).
- Produces:
  - `ClickProvider(settings)`:
    - `enabled()` iff service_id, merchant_id and secret are set;
    - `start()` returns a redirect to `https://my.click.uz/services/pay?service_id=…&merchant_id=…&amount=…&transaction_param={public_id}&return_url={webapp_url}`.
  - Handlers read form-encoded fields and always answer JSON.
  - `prepare` (action 0) signature: `md5(click_trans_id + service_id + SECRET + merchant_trans_id + amount + action + sign_time)`. `complete` (action 1) inserts `merchant_prepare_id` after `merchant_trans_id`.
  - Responses: `{click_trans_id, merchant_trans_id, merchant_prepare_id|merchant_confirm_id, error, error_note}`. Error codes:
    - `-1` sign;
    - `-2` amount (compare `Decimal(amount) == payment.amount`);
    - `-3` action;
    - `-4` already paid;
    - `-5` topup not found;
    - `-6` transaction not found (complete with an unknown prepare id);
    - `-8` request error;
    - `-9` cancelled. `complete` with `error < 0` from Click cancels the payment and returns `-9`.
  - `merchant_prepare_id` = `payment.id`. `complete` success calls `credit(provider_tx_id=click_trans_id)`. A repeated complete returns `-4` without a second credit.

- [ ] **Step 1: Write the failing tests**

```python
async def test_click_bad_sign(api): -> error -1
async def test_click_prepare_complete(api, services): balance +amount
async def test_click_amount_mismatch(api): -> -2
async def test_click_repeat_complete(api): second -> -4, one TOPUP tx
async def test_click_complete_with_click_error_cancels(api): error=-5017 from click -> payment CANCELLED, -9
```

- [ ] **Step 2: Run** — Expected: FAIL. **Step 3: Implement.** **Step 4: Run** `pytest -q` — Expected: PASS.

- [ ] **Step 5: Commit** — `"Add Click top-ups"`

---

### Task 10: Bot — /start banner + WebApp button; remove in-bot shop and Stars invoices

**Files:**
- Modify: `app/handlers/start.py`, `app/keyboards/user.py`, `app/main.py` (router list, `set_chat_menu_button`)
- Modify: `app/i18n/locales/{uz,ru,en}.py`
- Delete: `app/handlers/products.py`, `app/handlers/payments.py`, `app/handlers/views.py` (if only shop views remain; keep any helper still imported by orders/support)
- Modify: `app/handlers/orders.py`. Drop the checkout, promo and recipient handlers and keep the read-only list/detail used by support. Delete the file if support no longer imports it.
- Modify: `app/services/payment_service.py`. Remove `create_order_invoice`, `create_topup_invoice`, `validate_pre_checkout` and `process_successful_payment` (plus `_handle_unmatched`). Keep `pay_with_wallet`, `refund_order` (wallet refunds; for legacy `TELEGRAM_STARS` payments keep the gateway refund branch) and `reconcile_refunded_payment`. Keep `on_refunded_payment` in a small `app/handlers/stars_legacy.py`.
- Create: `app/assets/banner.jpg`, generated by a script in `scripts/make_banner.py` with Pillow **in the scratchpad only**. Commit the JPEG, not the script dependency. Size 1280×640, < 200 KB, obsidian background with gold/violet glow and the word "PREMORA".
- Test: update `tests/test_payments.py` and `tests/test_web_and_bot.py`; new `tests/test_start.py`

**Interfaces:**
- Consumes: `settings.webapp_url`, setting `welcome_banner` (Task 1/7).
- Produces:
  - `def shop_kb(t: Translator, webapp_url: str | None) -> InlineKeyboardMarkup`. Rows:
    - `[web_app "🛍 {t('start.open_shop')}"]` (omitted when the URL is None);
    - `[callback "💬 Yordam" → support home, callback "🌐 Til" → language]`.
  - `/start` sends:
    - `SendPhoto(photo=welcome_banner file_id or FSInputFile("app/assets/banner.jpg"), caption=t("welcome.new"|"welcome.back", name=…), reply_markup=shop_kb)`;
    - before that, `ReplyKeyboardRemove` once for users who had the old reply menu (send it with a short "✨" message only if `not is_new_user`).
  - On startup, `main.run()` calls `bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Do'kon", web_app=WebAppInfo(url=webapp_url)))` when `webapp_url` is set. Otherwise it logs a warning `webapp.url_missing`.
  - `USER_COMMANDS`: `start`, `support`, `language` only.

- [ ] **Step 1: Write the failing tests**

```python
async def test_start_sends_banner_with_webapp_button(dispatcher, bot_session, settings_with_webapp_url):
    # last call is SendPhoto; reply_markup.inline_keyboard[0][0].web_app.url == settings.webapp_url
async def test_start_without_webapp_url_has_no_web_app_button(...)
async def test_start_uses_admin_banner_file_id(...)
async def test_old_shop_callbacks_are_gone(dispatcher): products/payments routers not in dispatcher.sub_routers names
```

- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement.** Remove the tests that exercised Stars invoices and the in-bot checkout. Re-point wallet-payment and refund tests at `PurchaseService.buy` + `refund_order`.
- [ ] **Step 4: Run** `pytest -q && ruff check . && mypy app` — Expected: all PASS, no errors.

- [ ] **Step 5: Commit** — `"Open the shop as a Mini App from /start and drop in-bot checkout"`

---

### Task 11: Frontend scaffold, design tokens, API client, auth gate

**Files:**
- Create: `webapp/package.json`, `webapp/tsconfig.json`, `webapp/vite.config.ts`, `webapp/index.html`
- Create in `webapp/src/`:
  - `main.tsx`, `App.tsx`;
  - `lib/telegram.ts`, `lib/api.ts`, `lib/router.ts`, `lib/format.ts`, `lib/i18n.ts`, `lib/haptics.ts`;
  - `styles/tokens.css`, `styles/global.css`;
  - `components/` (Button, Card, Sheet, Tabs, Skeleton, Toast, TabBar, Money, Illustration);
  - `assets/illustrations/{stars,premium,gift}.svg`;
  - `i18n/{uz,ru,en}.ts`.
- Modify: `.gitignore` (`webapp/node_modules`, `webapp/dist`), `.dockerignore`

**Interfaces:**
- Produces:
  - `package.json`:
    - deps: `react@^18.3.1`, `react-dom@^18.3.1`, `lucide-react@^0.468.0`, `@fontsource/manrope@^5`;
    - devDeps: `vite@^5.4.11`, `@vitejs/plugin-react@^4.3.4`, `typescript@~5.6.3`, `@types/react`, `@types/react-dom`;
    - scripts: `dev`, `build: "tsc -b && vite build"`, `preview`.
  - `vite.config.ts`: `base: "/app/"`, `build.outDir: "dist"`, dev proxy `/api` → `http://localhost:8080`.
  - `index.html` loads `https://telegram.org/js/telegram-web-app.js` before the module script.
  - `lib/telegram.ts`:
    - `tg()`, which returns `window.Telegram?.WebApp`;
    - `initData(): string`;
    - `isInTelegram(): boolean` (initData non-empty);
    - `setupChrome()`, which calls `ready()`, `expand()`, sets the header/background colour to `--bg`, subscribes to `themeChanged`, and sets the CSS vars `--safe-top` / `--safe-bottom` from `contentSafeAreaInset` + `safeAreaInset`;
    - `backButton(onBack | null)`.
  - `lib/api.ts`:
    - `class ApiError extends Error { status; code; need?; }`;
    - `async function api<T>(path, init?): Promise<T>`, which prefixes `/api/app`, adds `Authorization: tma ${initData()}` and maps the error envelope;
    - typed helpers `getMe()`, `getCatalog()`, `checkRecipient(u)`, `quote(body)`, `createOrder(body)`, `listOrders(group, page)`, `getOrder(id)`, `getWallet()`, `createTopup(body)`, `getTopup(id)`, `uploadReceipt(id, file)`, `cancelTopup(id)`.
    - The TS types mirror the JSON shapes of Tasks 3–6 exactly.
  - `lib/router.ts`:
    - `useRoute(): {path, params, query}`;
    - `navigate(path, {replace?})`.
    - Hash based. Routes: `/`, `/catalog/:category`, `/checkout/:variantId`, `/order/:id`, `/orders`, `/wallet`, `/topup`, `/topup/:id`, `/profile`.
  - `lib/format.ts`: `formatMoney(n) → "10 250 so'm"` (narrow NBSP grouping), `formatDate(iso, lang)`.
  - `lib/i18n.ts`: `useT()` returns `t(key, vars?)`. The language comes from `/me`, falling back to `initDataUnsafe.user.language_code`.
  - `styles/tokens.css` — exact values from spec §7.1:
    - dark: `--bg:#0A0A10`, `--surface:rgba(255,255,255,.04)`, `--border:rgba(255,255,255,.08)`, `--text:#F4F1EA`, `--muted:#9A97A6`;
    - accents: `--gold-1:#F7D794`, `--gold-2:#E0A84E`, `--violet:#6D5BFF`, `--rose:#FF7AA8`;
    - `--radius:20px`;
    - light theme under `[data-theme=light]`: `--bg:#FAF7F2`, `--text:#16141C`, `--surface:rgba(0,0,0,.03)`, `--border:rgba(0,0,0,.07)`.
  - `App.tsx`:
    - outside Telegram, renders `<OpenInTelegram/>` (link `https://t.me/stars_uzsbot`);
    - otherwise loads `/me` (skeleton while loading, retry card on error) and renders the routed screen + `TabBar` (Home · Katalog · Hamyon · Profil).
  - Motion: 180 ms page transitions, disabled under `prefers-reduced-motion`.

- [ ] **Step 1:** `cd webapp && npm install` — Expected: `added N packages`, no errors. Commit `package-lock.json`.
- [ ] **Step 2:** Create the files above with placeholder screens (`<h1>` per route).
- [ ] **Step 3:** `npm run build` — Expected: `✓ built`. Check `gzip -c dist/assets/*.js | wc -c` < 122880.
- [ ] **Step 4: Commit** — `"Scaffold PREMORA Mini App frontend with design tokens and API client"`

---

### Task 12: Frontend shopping screens: Home, Catalog, Checkout, Order result

**Files:**
- Create: `webapp/src/screens/{Home,Catalog,Checkout,OrderDetail}.tsx` and matching `*.module.css`; `webapp/src/components/{RecipientField,PromoField,ConfirmSheet,StatusTimeline,Confetti}.tsx`

**Interfaces:**
- Consumes: the `lib/*` helpers and components from Task 11; the API shapes from Tasks 3–5.
- Produces (behaviour, spec §7.2 items 1–4):
  - **Home:**
    - header with avatar initial, name and balance pill → `/wallet`;
    - hero card;
    - three category tiles (`stars`, `premium`, `gifts`, each with its gradient and SVG) → `/catalog/:slug`;
    - "Ommabop" horizontal list (variants with `popular`);
    - last 3 orders.
  - **Catalog:**
    - segmented tabs Stars / Premium / Gifts (`replace` navigation);
    - 2-column grid of variant cards: quantity big, price with `formatMoney`, badge if `popular`;
    - an empty state if the category has no variants.
  - **Checkout:**
    - product card;
    - "Kimga?" segmented control O'zimga | Sovg'a qilish;
    - `RecipientField`: input + "Tekshirish" → `checkRecipient`. Result chip: green with avatar (`/api/app/recipient/avatar?username=` fetched with the auth header into a blob URL), amber warning text, or red invalid. "To'lovga o'tish" stays disabled until the check is verified or unverified;
    - `PromoField`: "Qo'llash" → `quote`; a green line `Chegirma −{pct or amount}`; an error message inline;
    - totals; "Balans: X · to'lovdan keyin: Y";
    - sticky bottom button:
      - if `total > balance`, label `"{need} to'ldirish"` → `/topup?amount={need rounded up to 1000}`;
      - else `ConfirmSheet` ("@ali uchun 50 Stars, 10 250 so'm. Tasdiqlaysizmi?") → `createOrder` with `idempotency_key = crypto.randomUUID()` generated once per checkout visit;
      - on 402, refetch `/me` and switch to the top-up label;
    - success → `navigate('/order/'+id, {replace:true})`, `notificationOccurred('success')`, confetti.
  - **OrderDetail:** status timeline (Qabul qilindi → To'landi → Yetkazilmoqda → Yetkazildi), recipient, amounts; polls every 5 s while `processing`.

- [ ] **Step 1:** Implement the screens.
- [ ] **Step 2:** `npm run build` — Expected: `✓ built`, bundle budget met.
- [ ] **Step 3: Commit** — `"Add Mini App home, catalog, checkout and order screens"`

---

### Task 13: Frontend money screens: Wallet, Top-up, Card transfer, Orders, Profile

**Files:**
- Create: `webapp/src/screens/{Wallet,Topup,TopupStatus,Orders,Profile}.tsx` and CSS modules; `webapp/src/components/{CountUp,CopyField,Countdown,ReceiptPicker}.tsx`

**Interfaces:**
- Consumes: Task 11 helpers; the API shapes from Task 6.
- Produces (spec §7.2 items 5–9):
  - **Wallet:**
    - balance card (card-shaped, PREMORA wordmark, `CountUp` animation on change);
    - "To'ldirish" button;
    - transaction list (credits green "+", debits neutral "−") from `getWallet()`.
  - **Topup:**
    - presets 20 000 … 500 000 and a free input (digits only, live grouping);
    - min/max from `/me`;
    - methods from `me.topup.methods`, each a row with a subtitle (card: "Humo · Uzcard · Visa · Mastercard" as text chips);
    - "Davom etish" → `createTopup`. Card → `/topup/:id`. Redirect → `tg().openLink(url)` then `/topup/:id`.
  - **TopupStatus:**
    - card: 3 steps, `CopyField` for each card number (copy + haptic), holder, exact amount, `Countdown` to `expires_at`;
    - `ReceiptPicker` (`accept="image/*"`, client-side reject > 10 MB) → `uploadReceipt`;
    - "Bekor qilish" while no receipt;
    - review → "Tekshirilmoqda" with a pulse;
    - polls `getTopup` every 5 s while pending/review;
    - succeeded → success state + CountUp + back to the wallet;
    - cancelled → reason.
  - **Orders:** filter tabs Hammasi/Jarayonda/Yetkazildi (map to groups `active`, `completed`, plus "all" = concatenation of the first page of each, sorted by `created_at`) and infinite "Ko'proq".
  - **Profile:**
    - language selector (`PATCH /me`, re-render);
    - "Yordam" → `tg().openTelegramLink('https://t.me/stars_uzsbot?start=support')`;
    - terms text sheet;
    - version from `import.meta.env`.

Add `start=support` handling to `cmd_start` in Task 13's commit: payload `support` opens the support home instead of referral attribution.

- [ ] **Step 1:** Implement the screens and the `support` deep-link branch, plus a test `test_start_support_payload_opens_support` in `tests/test_start.py`.
- [ ] **Step 2:** `npm run build` and `pytest tests/test_start.py -q` — Expected: build OK, tests PASS.
- [ ] **Step 3: Commit** — `"Add Mini App wallet, top-up, orders and profile screens"`

---

### Task 14: Serve the SPA, security headers, Docker Node stage, docs, visual check

**Files:**
- Modify: `app/web/server.py`, `Dockerfile`, `.dockerignore`, `README.md`, `.env.example`
- Create: `tests/test_spa.py`, `scripts/screenshots.mjs` (Playwright; mocks `/api/app/*` with fixtures so it runs without a bot)

**Interfaces:**
- Consumes: `settings.webapp_dist_dir` (Task 1); the build output (Tasks 11–13).
- Produces:
  - Routes:
    - `GET /app` → 301 `/app/`;
    - `GET /app/` and any `/app/{tail}` without a dot → `index.html` with `Cache-Control: no-cache`;
    - `/app/assets/*` → static with `Cache-Control: public, max-age=31536000, immutable`.
    - If the dist dir is missing, `/app/` returns 503 `"Mini App is not built"` and the bot keeps running.
  - CSP on `/app/*` responses: `default-src 'self'; script-src 'self' https://telegram.org; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; frame-ancestors https://web.telegram.org https://*.telegram.org`. Remove `X-Frame-Options: DENY` for `/app/*` only, because Telegram Web embeds it in an iframe.
  - Dockerfile:
    - new first stage `FROM node:20-alpine AS webapp`, `WORKDIR /w`, `COPY webapp/package*.json ./`, `RUN npm ci`, `COPY webapp ./`, `RUN npm run build`;
    - runtime `COPY --from=webapp /w/dist ./webapp/dist`.
  - README: Mini App section (WEBAPP_URL, card settings, Payme/Click env and webhook URLs `https://<domain>/payments/payme`, `/payments/click/prepare`, `/payments/click/complete`, Telegram policy risk C1, manual Stars delivery C2).
  - `.env.example` gains the new variables with empty values.

- [ ] **Step 1: Write the failing tests**

```python
async def test_spa_index_and_fallback(api_with_dist): /app/ and /app/wallet -> 200 text/html, no-cache, CSP present, no X-Frame-Options
async def test_spa_assets_immutable(api_with_dist)
async def test_spa_missing_dist_503(api)
async def test_api_still_has_x_frame_options(api, auth)
```

- [ ] **Step 2: Run** — Expected: FAIL. **Step 3: Implement.** **Step 4: Run** `pytest -q && ruff check . && mypy app` — Expected: PASS.

- [ ] **Step 5: Visual check.**
  - Run `node scripts/screenshots.mjs` against `vite preview`. It takes screenshots at 390×844 with deviceScaleFactor 2, in dark and light, of: Home, Catalog (Stars), Checkout (gift, verified + promo), Wallet, TopupStatus (card).
  - Output goes to `docs/screenshots/`. Inspect each image and fix any overflow, clipping or contrast problem.
- [ ] **Step 6: Docker build.** `docker build -t premora-app .` (use the sandbox CA workaround from the earlier session if TLS fails). Then run the container against the local Postgres. Expected: `/health` 200, `/app/` 200.
- [ ] **Step 7: Commit and push** — `"Serve the Mini App from the bot server and document deployment"`, then `git push -u origin claude/tender-ride-i22apu`.

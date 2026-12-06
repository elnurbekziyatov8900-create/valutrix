# Connecting your bots to PREMORA

Your existing bots (Birthday, IELTS, Grandmaster, …) send their users to PREMORA through **deep links**.
PREMORA records which bot each customer came from (first touch, never overwritten) and reports users,
purchases, revenue and conversion per bot in `/admin → 🔗 Referral Sources`.

## 1. Create a source per bot

The seed command already creates `birthday`, `ielts`, `grandmaster` and `ziyo`:

```bash
python -m app.cli seed
python -m app.cli links
```

Add more with `/admin → 🔗 Referral Sources → New source` or `python -m app.cli source <code> "<name>" [bot_username]`.
Campaigns (e.g. `ny2027`) give separate statistics inside a source.

## 2a. Simplest integration — just a link (no code, no API)

```
https://t.me/<premora_bot>?start=source_birthday
https://t.me/<premora_bot>?start=source_birthday_ny2027   # with a campaign
```

Put it in a button, the bot description or a menu.

## 2b. Recommended — the promo client

Copy [`premora_promo.py`](premora_promo.py) into the partner bot (it needs only aiogram) and see
[`examples/partner_bot.py`](examples/partner_bot.py). With `api_url` + `api_key` configured, the text,
photo and button come from PREMORA (`/admin → 📢 Advertisements`), so you change promos without redeploying the
partner bots. Without them, a built-in en/uz/ru template is used.

Get the API key with `/admin → 🔗 Referral Sources → <source> → 🔑 Generate API key` or `python -m app.cli api-key birthday`.
It is shown **once**; store it in the partner bot's environment (`PREMORA_API_KEY`), never in code.

## Rules the client enforces

* Promos are sent **only to private chats** of users who are already talking to the partner bot.
* Group and channel chat ids are refused — no group spam, no broadcasts.
* Automatic mentions are capped per user (default: once every 3 days); `/premium` style commands can
  pass `force=True` because the user explicitly asked.
* If PREMORA is down the partner bot keeps working (fallback template, short timeouts).

## Partner API

| Method | Path | Header | Response |
|---|---|---|---|
| GET | `/api/v1/promo?lang=uz` | `X-Premora-Key` | `{text, parse_mode, photo_url, button:{text,url}, deep_link, advertisement_id}` |
| GET | `/api/v1/link?campaign=ny2027` | `X-Premora-Key` | `{deep_link}` |

Errors: `401 invalid_api_key`, `429 rate_limited`, `400 invalid_campaign`, `404 unknown_campaign`.

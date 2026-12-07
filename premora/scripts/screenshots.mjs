// Screenshots of the Mini App for visual review (no bot or database needed).
//
//   cd webapp && npm run build && cd .. && node scripts/screenshots.mjs
//
// Starts `vite preview`, fakes the Telegram WebApp object and answers /api/app/* from fixtures,
// then saves 390×844 @2x PNGs (dark and light) to docs/screenshots/.
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const OUT = path.join(ROOT, "docs", "screenshots");
const PORT = Number(process.env.PREVIEW_PORT || 4173);
const BASE = `http://localhost:${PORT}/app/`;

const inMinutes = (m) => new Date(Date.now() + m * 60_000).toISOString();
const variant = (id, name, quantity, price, popular = false) => ({ id, name, quantity, price, popular });
const order = (id, status, extra = {}) => ({
  id, status, product: "Telegram Stars", variant: "100 Stars", quantity: 100,
  subtotal: 25000, discount: 0, total: 25000, recipient: null,
  created_at: "2026-12-06T10:00:00Z",
  paid_at: status === "pending" ? null : "2026-12-06T10:00:05Z",
  delivered_at: status === "delivered" ? "2026-12-06T10:12:00Z" : null,
  ...extra,
});

const FIXTURES = {
  me: {
    id: 1, first_name: "Aziz", username: "aziz", language: "uz", balance: 30000, currency: "UZS",
    bot_username: "stars_uzsbot",
    topup: { min: 5000, max: 5000000, presets: [20000, 50000, 100000, 200000, 500000, 1000000], methods: ["CARD_TRANSFER", "PAYME", "CLICK"] },
  },
  catalog: {
    categories: [
      { slug: "stars", name: "Telegram Stars", emoji: "⭐", products: [{ id: 1, name: "Telegram Stars", description: "Stars are delivered by our team, usually within minutes.", delivery: "MANUAL",
        variants: [variant(1, "50 Stars", 50, 13000), variant(2, "100 Stars", 100, 25000, true), variant(3, "250 Stars", 250, 62000), variant(4, "500 Stars", 500, 122000), variant(5, "1000 Stars", 1000, 240000)] }] },
      { slug: "premium", name: "Telegram Premium", emoji: "💎", products: [{ id: 2, name: "Telegram Premium", description: "Official Telegram Premium subscription.", delivery: "TELEGRAM_PREMIUM_GIFT",
        variants: [variant(6, "3 months", 3, 239000, true), variant(7, "6 months", 6, 319000), variant(8, "12 months", 12, 549000)] }] },
      { slug: "gifts", name: "Telegram Gifts", emoji: "🎁", products: [] },
    ],
  },
  orders: {
    active: [order("PRM-A1B2C3", "processing", { recipient: "@ali" })],
    completed: [order("PRM-Z9Y8X7", "delivered", { product: "Telegram Premium", variant: "3 months", quantity: 3, subtotal: 239000, total: 239000 })],
    cancelled: [],
  },
  wallet: {
    balance: 30000, currency: "UZS",
    transactions: [
      { id: 3, type: "PURCHASE", amount: 25000, delta: -25000, balance_after: 30000, created_at: "2026-12-06T10:00:05Z" },
      { id: 2, type: "TOPUP", amount: 50000, delta: 50000, balance_after: 55000, created_at: "2026-12-05T09:00:00Z" },
    ],
  },
};

function answer(route, method, body) {
  if (route === "/me") return FIXTURES.me;
  if (route === "/catalog") return FIXTURES.catalog;
  if (route === "/wallet") return FIXTURES.wallet;
  if (route.startsWith("/orders?")) {
    const group = new URLSearchParams(route.split("?")[1]).get("group");
    return { orders: FIXTURES.orders[group] ?? [], has_more: false };
  }
  if (route === "/recipient/check") return { status: "verified", username: String(body.username || "").replace("@", ""), display_name: "Ali Valiyev", has_avatar: false };
  if (route === "/quote") return { subtotal: 25000, discount: 2500, total: 22500, promo: { ok: true, error_code: null, message: null } };
  if (route.startsWith("/topups/")) {
    return { id: "TOP-7F3K", amount: 50000, method: "CARD_TRANSFER", status: "pending", expires_at: inMinutes(25), cancel_reason: null,
      instructions: { kind: "card", cards: [{ label: "Humo", number: "9860 0000 1234 5678", holder: "PREMORA SHOP" }], url: null, expires_at: inMinutes(25) } };
  }
  return null;
}

const telegramStub = (scheme) => `window.Telegram = { WebApp: {
  initData: "query_id=screens&user=%7B%22id%22%3A1%7D&auth_date=1&hash=0", initDataUnsafe: { user: { id: 1, first_name: "Aziz", language_code: "uz" } },
  colorScheme: "${scheme}", themeParams: {}, platform: "ios", version: "8.0",
  ready() {}, expand() {}, isVersionAtLeast() { return true; }, setHeaderColor() {}, setBackgroundColor() {},
  onEvent() {}, offEvent() {}, disableVerticalSwipes() {}, openLink() {}, openTelegramLink() {},
  BackButton: { show() {}, hide() {}, onClick() {}, offClick() {} },
  HapticFeedback: { impactOccurred() {}, notificationOccurred() {}, selectionChanged() {} },
  safeAreaInset: { top: 0, bottom: 0 }, contentSafeAreaInset: { top: 0, bottom: 0 } } };`;

const SHOTS = [
  { name: "home", hash: "/" },
  { name: "catalog-stars", hash: "/catalog/stars" },
  {
    name: "checkout-gift", hash: "/checkout/2",
    async act(page) {
      await page.getByRole("tab", { name: /Sovg'a/ }).click();
      await page.getByPlaceholder("@username").fill("ali_valiyev");
      await page.getByRole("button", { name: "Tekshirish" }).click();
      await page.getByPlaceholder("Kodni kiriting").fill("WELCOME10");
      await page.getByRole("button", { name: "Qo'llash" }).click();
    },
  },
  { name: "wallet", hash: "/wallet" },
  { name: "topup-card", hash: "/topup/TOP-7F3K" },
];

async function waitForServer(url, tries = 60) {
  for (let i = 0; i < tries; i++) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error(`vite preview did not start on ${url}`);
}

const preview = spawn("npx", ["vite", "preview", "--port", String(PORT), "--strictPort"], {
  cwd: path.join(ROOT, "webapp"),
  stdio: "ignore",
});
try {
  await waitForServer(BASE);
  mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const errors = [];
  for (const scheme of ["dark", "light"]) {
    const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, colorScheme: scheme, reducedMotion: "reduce" });
    await context.route("**/telegram-web-app.js*", (r) => r.fulfill({ contentType: "text/javascript", body: telegramStub(scheme) }));
    await context.route("**/api/app/**", (r) => {
      const url = new URL(r.request().url());
      let body = {};
      try { body = JSON.parse(r.request().postData() || "{}"); } catch {}
      const data = answer(url.pathname.replace(/^\/api\/app/, "") + url.search, r.request().method(), body);
      return data === null
        ? r.fulfill({ status: 404, contentType: "application/json", body: '{"error":{"code":"not_found","message":"Not found"}}' })
        : r.fulfill({ contentType: "application/json", body: JSON.stringify(data) });
    });
    const page = await context.newPage();
    page.on("pageerror", (e) => errors.push(`${scheme}: ${e}`));
    for (const shot of SHOTS) {
      await page.goto(`${BASE}#${shot.hash}`);
      await page.waitForLoadState("networkidle");
      if (shot.act) await shot.act(page);
      await page.waitForTimeout(400);
      const file = path.join(OUT, `${shot.name}-${scheme}.png`);
      await page.screenshot({ path: file });
      console.log("saved", path.relative(ROOT, file));
    }
    await context.close();
  }
  await browser.close();
  if (errors.length) {
    console.error(errors.join("\n"));
    process.exitCode = 1;
  }
} finally {
  preview.kill();
}

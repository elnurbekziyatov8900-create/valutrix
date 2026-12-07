/** Typed client for the Mini App API (``/api/app``). Shapes mirror app/webapp_api exactly. */

import { initData } from "./telegram";

export type Language = "uz" | "ru" | "en";
export type TopupMethod = "CARD_TRANSFER" | "CLICK_QR" | "PAYME" | "CLICK";

export interface Me {
  id: number;
  first_name: string | null;
  username: string | null;
  language: string;
  balance: number;
  currency: string;
  bot_username: string;
  topup: { min: number; max: number; presets: number[]; methods: TopupMethod[] };
}

export interface Variant {
  id: number;
  name: string;
  quantity: number;
  price: number;
  popular: boolean;
  /** Telegram's own picture of a gift; null for other products. */
  image: string | null;
}

export interface Product {
  id: number;
  name: string;
  description: string;
  delivery: string;
  variants: Variant[];
}

export interface Category {
  slug: string;
  name: string;
  emoji: string;
  products: Product[];
}

export interface Catalog {
  categories: Category[];
}

export type RecipientStatus = "verified" | "unverified" | "invalid";

export interface RecipientCheck {
  status: RecipientStatus;
  username: string | null;
  display_name: string | null;
  has_avatar: boolean;
}

export interface Quote {
  subtotal: number;
  discount: number;
  total: number;
  promo: { ok: boolean; error_code: string | null; message: string | null };
}

export type OrderStatus = "pending" | "processing" | "delivered" | "cancelled" | "refunded";
export type OrderGroup = "active" | "completed" | "cancelled";

export interface Order {
  id: string;
  status: OrderStatus;
  product: string;
  variant: string;
  quantity: number;
  subtotal: number;
  discount: number;
  total: number;
  recipient: string | null;
  created_at: string | null;
  paid_at: string | null;
  delivered_at: string | null;
}

export interface OrderPage {
  orders: Order[];
  has_more: boolean;
}

export type TransactionType = "TOPUP" | "PURCHASE" | "STARS_PAYMENT" | "REFUND" | "ADJUSTMENT";

export interface WalletTransaction {
  id: number;
  type: TransactionType;
  amount: number;
  delta: number;
  balance_after: number | null;
  created_at: string;
}

export interface Wallet {
  balance: number;
  currency: string;
  transactions: WalletTransaction[];
}

export type TopupStatus = "pending" | "review" | "succeeded" | "cancelled";

export interface TopupCard {
  label: string;
  number: string;
  holder: string;
}

export interface Topup {
  id: string;
  amount: number;
  method: TopupMethod;
  status: TopupStatus;
  expires_at: string | null;
  cancel_reason: string | null;
  instructions: {
    kind: "card" | "redirect" | "click_qr";
    cards: TopupCard[];
    url: string | null;
    expires_at: string | null;
  } | null;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly need?: number;

  constructor(status: number, code: string, message: string, need?: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.need = need;
  }
}

const PREFIX = `${import.meta.env.BASE_URL.replace(/\/app\/$/, "/")}api/app`;

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Authorization", `tma ${initData()}`);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(`${PREFIX}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "network", "");
  }
  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = null;
    }
  }
  if (!response.ok) {
    const error = (body as { error?: { code?: string; message?: string; need?: number } } | null)?.error;
    throw new ApiError(response.status, error?.code ?? "http_error", error?.message ?? "", error?.need);
  }
  return body as T;
}

const json = (data: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(data) });

export const getMe = () => api<Me>("/me");
export const setLanguage = (language: Language) =>
  api<Me>("/me", { method: "PATCH", body: JSON.stringify({ language }) });
export const getCatalog = () => api<Catalog>("/catalog");
export const checkRecipient = (username: string) =>
  api<RecipientCheck>("/recipient/check", json({ username }));
export const recipientAvatarUrl = (username: string) =>
  `${PREFIX}/recipient/avatar?username=${encodeURIComponent(username)}`;
export const quote = (body: { variant_id: number; promo_code?: string | null }) =>
  api<Quote>("/quote", json(body));
export const createOrder = (body: {
  variant_id: number;
  recipient_username?: string | null;
  promo_code?: string | null;
  idempotency_key: string;
}) => api<Order>("/orders", json(body));
export const listOrders = (group: OrderGroup, page = 0) =>
  api<OrderPage>(`/orders?group=${group}&page=${page}`);
export const getOrder = (id: string) => api<Order>(`/orders/${encodeURIComponent(id)}`);
export const getWallet = () => api<Wallet>("/wallet");
export const createTopup = (body: { amount: number; method: TopupMethod }) =>
  api<Topup>("/topups", json(body));
export const getTopup = (id: string) => api<Topup>(`/topups/${encodeURIComponent(id)}`);
export const cancelTopup = (id: string) =>
  api<Topup>(`/topups/${encodeURIComponent(id)}/cancel`, { method: "POST" });
export function uploadReceipt(id: string, file: File): Promise<Topup> {
  const form = new FormData();
  form.append("file", file, file.name || "receipt.jpg");
  return api<Topup>(`/topups/${encodeURIComponent(id)}/receipt`, { method: "POST", body: form });
}

/** A random key for one checkout attempt (the server maps it to exactly one order). */
export function newIdempotencyKey(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

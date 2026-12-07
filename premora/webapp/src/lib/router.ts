/** A tiny hash router: ``#/path?query``. No library, no history API (works inside Telegram's webview). */

import { useEffect, useState } from "react";

export type RouteName =
  | "home"
  | "catalog"
  | "checkout"
  | "order"
  | "orders"
  | "wallet"
  | "topup"
  | "topupStatus"
  | "profile"
  | "notFound";

export interface Route {
  name: RouteName;
  path: string;
  params: Record<string, string>;
  query: URLSearchParams;
}

const PATTERNS: Array<[RouteName, RegExp, string[]]> = [
  ["home", /^\/$/, []],
  ["catalog", /^\/catalog(?:\/([\w-]+))?$/, ["category"]],
  ["checkout", /^\/checkout\/(\d+)$/, ["variantId"]],
  ["order", /^\/orders?\/([\w-]+)$/, ["id"]], // /orders/:id (bot notices) and /order/:id
  ["orders", /^\/orders$/, []],
  ["wallet", /^\/wallet$/, []],
  ["topup", /^\/topup$/, []],
  ["topupStatus", /^\/topup\/([\w-]+)$/, ["id"]],
  ["profile", /^\/profile$/, []],
];

/**
 * Split a location hash into the app path and its own query.
 *
 * Telegram opens a Mini App with its launch parameters (``tgWebAppData=…&tgWebAppVersion=…``) in the
 * hash: as the whole hash, or after our path with ``?`` or ``&``. telegram-web-app.js has already read
 * them, so they are dropped here and never taken for a page.
 */
function splitHash(hash: string): { path: string; query: URLSearchParams } {
  const raw = hash.replace(/^#/, "");
  const cut = raw.search(/[?&]/);
  let pathPart = cut < 0 ? raw : raw.slice(0, cut);
  let queryPart = cut < 0 ? "" : raw.slice(cut + 1);
  if (pathPart.includes("=")) {
    // No path at all: the hash is only parameters.
    queryPart = queryPart ? `${pathPart}&${queryPart}` : pathPart;
    pathPart = "";
  }
  const query = new URLSearchParams(queryPart);
  for (const key of [...query.keys()]) {
    if (key.startsWith("tgWebApp")) query.delete(key);
  }
  const path = pathPart.startsWith("/") ? pathPart : `/${pathPart}`;
  return { path, query };
}

/** The hash to show after launch: the app's own path and query, without Telegram's parameters. */
export function launchHash(hash: string): string {
  const { path, query } = splitHash(hash);
  const rest = query.toString();
  return `#${path}${rest ? `?${rest}` : ""}`;
}

export function parseHash(hash: string): Route {
  const { path, query } = splitHash(hash);
  for (const [name, pattern, keys] of PATTERNS) {
    const match = pattern.exec(path);
    if (match) {
      const params: Record<string, string> = {};
      keys.forEach((key, i) => {
        const value = match[i + 1];
        if (value !== undefined) params[key] = decodeURIComponent(value);
      });
      return { name, path, params, query };
    }
  }
  return { name: "notFound", path, params: {}, query };
}

export function navigate(path: string, options: { replace?: boolean } = {}): void {
  const target = `#${path}`;
  if (options.replace) {
    history.replaceState(null, "", target);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  } else if (location.hash !== target) {
    location.hash = target;
  }
}

export function back(fallback = "/"): void {
  if (history.length > 1) history.back();
  else navigate(fallback, { replace: true });
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => {
    // Clean Telegram's launch parameters out of the address once, so links and "back" stay tidy.
    const clean = launchHash(location.hash);
    if (clean !== location.hash) history.replaceState(null, "", clean);
    return parseHash(clean);
  });
  useEffect(() => {
    const onChange = () => setRoute(parseHash(location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

/** Top-level tabs (the tab bar). Everything else is an inner page with a back button. */
export const TAB_ROUTES: RouteName[] = ["home", "catalog", "wallet", "profile"];

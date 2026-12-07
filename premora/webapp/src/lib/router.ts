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

export function parseHash(hash: string): Route {
  const raw = hash.replace(/^#/, "") || "/";
  const [pathPart = "/", queryPart = ""] = raw.split("?", 2);
  const path = pathPart.startsWith("/") ? pathPart : `/${pathPart}`;
  const query = new URLSearchParams(queryPart);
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
  const [route, setRoute] = useState(() => parseHash(location.hash));
  useEffect(() => {
    const onChange = () => setRoute(parseHash(location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

/** Top-level tabs (the tab bar). Everything else is an inner page with a back button. */
export const TAB_ROUTES: RouteName[] = ["home", "catalog", "wallet", "profile"];

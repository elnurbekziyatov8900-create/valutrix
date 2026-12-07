import { describe, expect, it } from "vitest";

import { launchHash, parseHash } from "./router";

const TG = "tgWebAppData=query_id%3DAAE%26user%3D%257B%257D&tgWebAppVersion=8.0&tgWebAppPlatform=ios";

describe("parseHash with Telegram launch parameters", () => {
  it("opens home when Telegram puts its parameters in an empty hash", () => {
    expect(parseHash(`#${TG}`).name).toBe("home");
  });

  it("keeps the deep-linked page when Telegram appends its parameters with ?", () => {
    const route = parseHash(`#/orders/ORD123?${TG}`);
    expect(route.name).toBe("order");
    expect(route.params.id).toBe("ORD123");
    expect(route.query.has("tgWebAppData")).toBe(false);
  });

  it("keeps the deep-linked page when Telegram appends its parameters with &", () => {
    const route = parseHash(`#/wallet&${TG}`);
    expect(route.name).toBe("wallet");
  });

  it("keeps the app's own query next to Telegram's", () => {
    const route = parseHash(`#/order/ORD1?new=1&${TG}`);
    expect(route.name).toBe("order");
    expect(route.query.get("new")).toBe("1");
    expect(route.query.has("tgWebAppVersion")).toBe(false);
  });

  it("still reports unknown pages", () => {
    expect(parseHash("#/nope").name).toBe("notFound");
  });
});

describe("launchHash", () => {
  it("drops Telegram parameters from the address", () => {
    expect(launchHash(`#${TG}`)).toBe("#/");
    expect(launchHash(`#/orders/ORD123?${TG}`)).toBe("#/orders/ORD123");
    expect(launchHash(`#/order/ORD1?new=1&${TG}`)).toBe("#/order/ORD1?new=1");
  });
});

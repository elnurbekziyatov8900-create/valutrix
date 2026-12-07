import { PackageOpen } from "lucide-react";
import { useCallback, useState } from "react";

import { ErrorCard, useToast } from "../components/chrome";
import { OrderItem } from "../components/cards";
import { Button, Message, Skeleton, Tabs } from "../components/ui";
import { listOrders, type Order, type OrderGroup } from "../lib/api";
import { errorMessage, useT } from "../lib/i18n";
import { navigate, type Route } from "../lib/router";
import { useApi } from "../lib/useApi";
import s from "../styles/shop.module.css";

type Filter = "all" | "active" | "completed";
const GROUPS: Record<Filter, OrderGroup[]> = {
  all: ["active", "completed", "cancelled"],
  active: ["active"],
  completed: ["completed"],
};

interface Feed {
  orders: Order[];
  /** next page per group, or absent when that group is exhausted */
  next: Partial<Record<OrderGroup, number>>;
}

const byNewest = (a: Order, b: Order) => (b.created_at ?? "").localeCompare(a.created_at ?? "");

async function loadPages(groups: OrderGroup[], pages: Partial<Record<OrderGroup, number>>): Promise<Feed> {
  const results = await Promise.all(groups.map((g) => listOrders(g, pages[g] ?? 0)));
  const next: Feed["next"] = {};
  results.forEach((page, i) => {
    const group = groups[i];
    if (group && page.has_more) next[group] = (pages[group] ?? 0) + 1;
  });
  return { orders: results.flatMap((r) => r.orders), next };
}

export default function Orders({ route }: { route: Route }) {
  const t = useT();
  const toast = useToast();
  const raw = route.query.get("filter");
  const filter: Filter = raw === "active" || raw === "completed" ? raw : "all";
  const feed = useApi(`orders:list:${filter}`, async () => {
    const first = await loadPages(GROUPS[filter], {});
    return { ...first, orders: first.orders.sort(byNewest) };
  });
  const [loadingMore, setLoadingMore] = useState(false);

  const more = useCallback(async () => {
    if (!feed.data) return;
    const groups = Object.keys(feed.data.next) as OrderGroup[];
    if (!groups.length) return;
    setLoadingMore(true);
    try {
      const page = await loadPages(groups, feed.data.next);
      const seen = new Set(feed.data.orders.map((o) => o.id));
      feed.setData({
        orders: [...feed.data.orders, ...page.orders.filter((o) => !seen.has(o.id))].sort(byNewest),
        next: page.next,
      });
    } catch (err) {
      toast(errorMessage(t, err), "error");
    } finally {
      setLoadingMore(false);
    }
  }, [feed, t, toast]);

  return (
    <main className="page page--inner">
      <h1>{t("orders.title")}</h1>
      <Tabs
        label={t("orders.title")}
        items={[
          { value: "all" as Filter, label: t("orders.all") },
          { value: "active" as Filter, label: t("orders.active") },
          { value: "completed" as Filter, label: t("orders.completed") },
        ]}
        value={filter}
        onChange={(value) => navigate(value === "all" ? "/orders" : `/orders?filter=${value}`, { replace: true })}
      />
      {feed.data ? (
        feed.data.orders.length ? (
          <div className={s.list}>
            {feed.data.orders.map((order) => (
              <OrderItem key={order.id} order={order} />
            ))}
            {Object.keys(feed.data.next).length > 0 && (
              <Button variant="secondary" block loading={loadingMore} onClick={() => void more()}>
                {t("common.more")}
              </Button>
            )}
          </div>
        ) : (
          <Message
            icon={<PackageOpen size={28} aria-hidden />}
            text={t("orders.empty")}
            action={<Button onClick={() => navigate("/catalog")}>{t("home.hero_cta")}</Button>}
          />
        )
      ) : feed.error ? (
        <ErrorCard error={feed.error} onRetry={() => void feed.reload()} />
      ) : (
        [0, 1, 2].map((i) => <Skeleton key={i} height={72} radius={20} />)
      )}
    </main>
  );
}

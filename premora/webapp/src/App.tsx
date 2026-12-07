/** Root: Telegram gate → /me bootstrap → routed screen + tab bar. */

import { useCallback, useEffect, useMemo, useState, type ComponentType } from "react";

import { BootSkeleton, ErrorCard, OpenInTelegram, TabBar, ToastProvider } from "./components/chrome";
import { Skeleton } from "./components/ui";
import { getMe, type Me } from "./lib/api";
import { I18nProvider, resolveLanguage } from "./lib/i18n";
import { MeContext } from "./lib/me";
import { back, TAB_ROUTES, useRoute, type Route, type RouteName } from "./lib/router";
import { backButton, isInTelegram } from "./lib/telegram";
import Catalog from "./screens/Catalog";
import Checkout from "./screens/Checkout";
import Home from "./screens/Home";
import NotFound from "./screens/NotFound";
import OrderDetail from "./screens/OrderDetail";
import Orders from "./screens/Orders";
import Profile from "./screens/Profile";
import Topup from "./screens/Topup";
import TopupStatus from "./screens/TopupStatus";
import Wallet from "./screens/Wallet";

const SCREENS: Record<RouteName, ComponentType<{ route: Route }>> = {
  home: Home,
  catalog: Catalog,
  checkout: Checkout,
  order: OrderDetail,
  orders: Orders,
  wallet: Wallet,
  topup: Topup,
  topupStatus: TopupStatus,
  profile: Profile,
  notFound: NotFound,
};

/** Where the Telegram back button leads when there is no history (deep link straight into a page). */
const PARENT: Partial<Record<RouteName, string>> = {
  checkout: "/catalog",
  order: "/orders",
  orders: "/profile",
  topup: "/wallet",
  topupStatus: "/wallet",
  notFound: "/",
};

export default function App() {
  if (!isInTelegram()) {
    return (
      <I18nProvider lang={resolveLanguage()}>
        <OpenInTelegram />
      </I18nProvider>
    );
  }
  return <Shell />;
}

function Shell() {
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<unknown>(null);

  const refresh = useCallback(async () => {
    try {
      const fresh = await getMe();
      setMe(fresh);
      setError(null);
      return fresh;
    } catch (err) {
      setError(err);
      return undefined;
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const meValue = useMemo(() => (me ? { me, refresh, update: setMe } : null), [me, refresh]);
  const lang = resolveLanguage(me?.language);

  return (
    <I18nProvider lang={lang}>
      <ToastProvider>
        {meValue ? (
          <MeContext.Provider value={meValue}>
            <Routed />
          </MeContext.Provider>
        ) : error ? (
          <BootSkeleton>
            <ErrorCard
              error={error}
              onRetry={() => {
                setError(null);
                void refresh();
              }}
            />
          </BootSkeleton>
        ) : (
          <BootSkeleton>
            <Skeleton height={28} width="55%" />
            <Skeleton height={180} radius={24} />
            <Skeleton height={96} radius={20} />
            <Skeleton height={96} radius={20} />
          </BootSkeleton>
        )}
      </ToastProvider>
    </I18nProvider>
  );
}

function Routed() {
  const route = useRoute();
  const isTab = TAB_ROUTES.includes(route.name);

  useEffect(() => {
    backButton(isTab ? null : () => back(PARENT[route.name] ?? "/"));
    window.scrollTo(0, 0);
  }, [isTab, route.name, route.path]);

  const Screen = SCREENS[route.name];
  return (
    <>
      <Screen key={route.path} route={route} />
      {isTab && <TabBar active={route.name} />}
    </>
  );
}

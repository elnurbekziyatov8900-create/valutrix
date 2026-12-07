import { PackageOpen } from "lucide-react";

import { ErrorCard } from "../components/chrome";
import { VariantCard } from "../components/cards";
import { Illustration, illustrationFor, Message, Skeleton, Tabs } from "../components/ui";
import { getCatalog } from "../lib/api";
import { categoryHint, categoryTitle } from "../lib/catalog";
import { useT } from "../lib/i18n";
import { navigate, type Route } from "../lib/router";
import { useApi } from "../lib/useApi";
import s from "../styles/shop.module.css";

export default function Catalog({ route }: { route: Route }) {
  const t = useT();
  const catalog = useApi("catalog", getCatalog);
  const categories = catalog.data?.categories ?? [];
  const active = categories.find((c) => c.slug === route.params.category) ?? categories[0];

  return (
    <main className="page">
      <h1>{t("catalog.title")}</h1>
      {catalog.error && !catalog.data ? (
        <ErrorCard error={catalog.error} onRetry={() => void catalog.reload()} />
      ) : !active ? (
        catalog.data ? (
          <Message icon={<PackageOpen size={28} aria-hidden />} text={t("catalog.empty")} />
        ) : (
          <>
            <Skeleton height={44} radius={14} />
            <div className={s.grid}>
              {[0, 1, 2, 3].map((i) => (
                <Skeleton key={i} height={150} radius={20} />
              ))}
            </div>
          </>
        )
      ) : (
        <>
          <Tabs
            label={t("catalog.title")}
            items={categories.map((c) => ({ value: c.slug, label: categoryTitle(c, t).replace(/^Telegram /, "") }))}
            value={active.slug}
            onChange={(slug) => navigate(`/catalog/${slug}`, { replace: true })}
          />
          <div className={s.categoryHead}>
            <Illustration kind={illustrationFor(active.slug)} size={48} />
            <div>
              <h2>{categoryTitle(active, t)}</h2>
              {categoryHint(active, t) && <p className="muted">{categoryHint(active, t)}</p>}
            </div>
          </div>
          {active.products.some((p) => p.variants.length) ? (
            <div className={s.grid}>
              {active.products.flatMap((product) =>
                product.variants.map((variant) => (
                  <VariantCard key={variant.id} item={{ category: active, product, variant }} />
                )),
              )}
            </div>
          ) : (
            <Message icon={<PackageOpen size={28} aria-hidden />} text={t("catalog.empty")} />
          )}
        </>
      )}
    </main>
  );
}

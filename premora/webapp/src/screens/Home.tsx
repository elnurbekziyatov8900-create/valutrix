import { ArrowRight, Wallet } from "lucide-react";

import { ErrorCard } from "../components/chrome";
import { OrderItem, VariantCard } from "../components/cards";
import { Button, Illustration, illustrationFor, Skeleton } from "../components/ui";
import { Garland, NewYearCountdown } from "../components/winter";
import { getCatalog, listOrders, type Order } from "../lib/api";
import { allVariants, categoryTitle, cheapest } from "../lib/catalog";
import { groupDigits } from "../lib/format";
import { useT } from "../lib/i18n";
import { useMe } from "../lib/me";
import { navigate } from "../lib/router";
import { winterOn } from "../lib/season";
import { telegramUser } from "../lib/telegram";
import { useApi } from "../lib/useApi";
import s from "../styles/shop.module.css";

const TILE_BACKGROUND: Record<string, string> = {
  stars: "var(--stars-gradient)",
  premium: "var(--premium-gradient)",
  gifts: "var(--gifts-gradient)",
};

async function recentOrders(): Promise<Order[]> {
  const [active, completed] = await Promise.all([listOrders("active"), listOrders("completed")]);
  return [...active.orders, ...completed.orders]
    .sort((a, b) => (b.created_at ?? "").localeCompare(a.created_at ?? ""))
    .slice(0, 3);
}

export default function Home() {
  const t = useT();
  const { me } = useMe();
  const catalog = useApi("catalog", getCatalog);
  const recent = useApi("orders:recent", recentOrders);
  const name = me.first_name ?? telegramUser()?.first_name ?? me.username ?? "PREMORA";
  const winter = winterOn();
  const popular = catalog.data ? allVariants(catalog.data).filter((ref) => ref.variant.popular) : [];

  return (
    <main className="page">
      <header className={s.header}>
        <span className={s.avatar} aria-hidden>
          {name.slice(0, 1).toUpperCase()}
        </span>
        <span className={s.hello}>
          <span className="gold-text">PREMORA</span>
          <strong>{t("home.hello", { name })}</strong>
        </span>
        <button type="button" className={s.balancePill} onClick={() => navigate("/wallet")} aria-label={t("wallet.balance")}>
          <Wallet size={16} aria-hidden />
          {groupDigits(me.balance)}
        </button>
      </header>

      <section className={winter ? `${s.hero} ${s.heroWinter}` : s.hero}>
        {winter && <Garland />}
        <span className={s.heroArt} aria-hidden>
          <Illustration kind="premium" size={86} />
          <Illustration kind="stars" size={96} />
        </span>
        {winter && <NewYearCountdown />}
        <h1>{t(winter ? "winter.hero_title" : "home.hero_title")}</h1>
        <p>{t(winter ? "winter.hero_text" : "home.hero_text")}</p>
        <Button className={s.heroCta} size="small" icon={<ArrowRight size={16} aria-hidden />} onClick={() => navigate("/catalog")}>
          {t(winter ? "winter.hero_cta" : "home.hero_cta")}
        </Button>
      </section>

      <section className="section">
        <div className="section-head">
          <h2>{t("home.categories")}</h2>
        </div>
        {catalog.error && !catalog.data ? (
          <ErrorCard error={catalog.error} onRetry={() => void catalog.reload()} />
        ) : (
          <div className={s.tiles}>
            {catalog.data
              ? catalog.data.categories
                  .filter((c) => c.slug in TILE_BACKGROUND)
                  .map((category) => {
                    const from = cheapest(category);
                    return (
                      <button
                        key={category.slug}
                        type="button"
                        className={s.tile}
                        style={{ background: TILE_BACKGROUND[category.slug] }}
                        onClick={() => navigate(`/catalog/${category.slug}`)}
                      >
                        <Illustration kind={illustrationFor(category.slug)} size={52} />
                        <span>
                          <span className={s.tileTitle}>{categoryTitle(category, t)}</span>
                          {from !== null && (
                            <span className={s.tileFrom}>
                              <br />
                              {t("catalog.from", { price: groupDigits(from) })}
                            </span>
                          )}
                        </span>
                      </button>
                    );
                  })
              : [0, 1, 2].map((i) => <Skeleton key={i} height={132} radius={20} />)}
          </div>
        )}
      </section>

      {popular.length > 0 && (
        <section className="section">
          <div className="section-head">
            <h2>{t("home.popular")}</h2>
          </div>
          <div className={s.scroller}>
            {popular.map((ref) => (
              <VariantCard key={ref.variant.id} item={ref} />
            ))}
          </div>
        </section>
      )}

      <section className="section">
        <div className="section-head">
          <h2>{t("home.recent")}</h2>
          {recent.data && recent.data.length > 0 && (
            <button type="button" className="link-button" onClick={() => navigate("/orders")}>
              {t("home.all_orders")}
            </button>
          )}
        </div>
        {recent.data ? (
          recent.data.length ? (
            <div className={s.list}>
              {recent.data.map((order) => (
                <OrderItem key={order.id} order={order} />
              ))}
            </div>
          ) : (
            <p className="muted">{t("home.recent_empty")}</p>
          )
        ) : recent.error ? (
          <ErrorCard error={recent.error} onRetry={() => void recent.reload()} />
        ) : (
          <Skeleton height={72} radius={20} />
        )}
      </section>
    </main>
  );
}

import { Check, LifeBuoy } from "lucide-react";
import { useEffect } from "react";

import { Confetti, ErrorCard } from "../components/chrome";
import { StatusBadge } from "../components/cards";
import { StatusTimeline } from "../components/StatusTimeline";
import { Button, Card, Illustration, illustrationFor, Money, Row, Skeleton } from "../components/ui";
import { getOrder } from "../lib/api";
import { orderTitle } from "../lib/catalog";
import { useT } from "../lib/i18n";
import { useMe } from "../lib/me";
import { navigate, type Route } from "../lib/router";
import { openTelegramLink } from "../lib/telegram";
import { useApi } from "../lib/useApi";
import s from "../styles/shop.module.css";

const POLL_MS = 5000;

export default function OrderDetail({ route }: { route: Route }) {
  const t = useT();
  const { me } = useMe();
  const id = route.params.id ?? "";
  const isNew = route.query.get("new") === "1";
  const order = useApi(`orders:${id}`, () => getOrder(id));
  const status = order.data?.status;

  useEffect(() => {
    if (status !== "processing" && status !== "pending") return;
    const timer = window.setInterval(() => void order.reload(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [status]);

  if (!order.data) {
    return (
      <main className="page page--inner">
        {order.error ? (
          <ErrorCard error={order.error} onRetry={() => void order.reload()} />
        ) : (
          <>
            <Skeleton height={120} radius={20} />
            <Skeleton height={200} radius={20} />
          </>
        )}
      </main>
    );
  }

  const o = order.data;
  return (
    <main className="page page--inner">
      <Confetti run={isNew} />
      {isNew ? (
        <div className={s.resultHead}>
          <span className={s.resultIcon}>
            <Check size={36} strokeWidth={3} aria-hidden />
          </span>
          <h1>{t("result.title")}</h1>
          <p className="muted">{t("result.text", { id: o.id })}</p>
        </div>
      ) : (
        <div className="section-head" style={{ alignItems: "center" }}>
          <h1 className={s.orderTitle}>{t("order.title", { id: o.id })}</h1>
          <StatusBadge status={o.status} />
        </div>
      )}

      <Card className={s.product}>
        <Illustration kind={illustrationFor(o.product.toLowerCase())} size={56} />
        <div className={s.productBody}>
          <h2>{orderTitle(o, t)}</h2>
          <p className="muted">{o.product}</p>
        </div>
        {isNew && <StatusBadge status={o.status} />}
      </Card>

      <Card>
        <section className="section">
          <h2>{t("order.timeline")}</h2>
          <StatusTimeline order={o} />
        </section>
      </Card>

      <Card className={s.totals}>
        <Row label={t("order.recipient")}>{o.recipient ?? t("order.self")}</Row>
        <Row label={t("order.subtotal")}>
          <Money value={o.subtotal} />
        </Row>
        {o.discount > 0 && (
          <Row label={t("order.discount")}>
            <span className={s.discount}>
              −<Money value={o.discount} />
            </span>
          </Row>
        )}
        <div className={s.totalRow}>
          <span>{t("order.total")}</span>
          <Money value={o.total} gold />
        </div>
      </Card>

      {isNew ? (
        <div className={s.resultActions}>
          <Button variant="secondary" onClick={() => navigate("/orders", { replace: true })}>
            {t("result.my_orders")}
          </Button>
          <Button onClick={() => navigate("/", { replace: true })}>{t("result.home")}</Button>
        </div>
      ) : (
        <Button
          variant="secondary"
          block
          icon={<LifeBuoy size={18} aria-hidden />}
          onClick={() => openTelegramLink(`https://t.me/${me.bot_username}?start=support`)}
        >
          {t("order.help")}
        </Button>
      )}
    </main>
  );
}

/** Variant and order cards used across screens. */

import { ChevronRight } from "lucide-react";

import type { Order, OrderStatus } from "../lib/api";
import { orderTitle, variantHeadline, type VariantRef } from "../lib/catalog";
import { formatDate } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import { navigate } from "../lib/router";
import s from "../styles/shop.module.css";
import { Badge, Card, Illustration, illustrationFor, Money, ProductArt } from "./ui";

export function VariantCard({ item }: { item: VariantRef }) {
  const t = useT();
  const { big, small } = variantHeadline(item, t);
  return (
    <Card
      className={s.variant}
      onClick={() => navigate(`/checkout/${item.variant.id}`)}
      ariaLabel={`${big} ${small}`}
    >
      <span className={s.variantTop}>
        <ProductArt image={item.variant.image} kind={illustrationFor(item.category.slug)} size={item.variant.image ? 56 : 40} />
        {item.variant.popular && <Badge tone="gold">{t("badge.popular")}</Badge>}
      </span>
      <span className={s.variantBig}>{big}</span>
      <span className={s.variantSmall}>{small}</span>
      <Money className={s.variantPrice} value={item.variant.price} />
    </Card>
  );
}

const STATUS_TONE: Record<OrderStatus, "gold" | "violet" | "green" | "red" | "muted"> = {
  pending: "muted",
  processing: "violet",
  delivered: "green",
  cancelled: "red",
  refunded: "muted",
};

export function StatusBadge({ status }: { status: OrderStatus }) {
  const t = useT();
  return <Badge tone={STATUS_TONE[status]}>{t(`status.${status}`)}</Badge>;
}

export function OrderItem({ order }: { order: Order }) {
  const t = useT();
  const lang = useLang();
  const kind = illustrationFor(`${order.product} ${order.variant}`.toLowerCase());
  return (
    <Card className={s.orderItem} onClick={() => navigate(`/order/${order.id}`)} ariaLabel={`#${order.id}`}>
      <Illustration kind={kind} size={40} />
      <span className={s.orderMain}>
        <strong>{orderTitle(order, t)}</strong>
        <span className={s.orderMeta}>
          #{order.id} · {formatDate(order.created_at, lang)}
          {order.recipient ? ` · ${order.recipient}` : ""}
        </span>
      </span>
      <span className={s.orderSide}>
        <Money value={order.total} />
        <StatusBadge status={order.status} />
      </span>
      <ChevronRight size={18} className="muted" aria-hidden />
    </Card>
  );
}

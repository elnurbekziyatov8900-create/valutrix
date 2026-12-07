import { Gift, User } from "lucide-react";
import { useState } from "react";

import { ErrorCard, StickyBar, useToast } from "../components/chrome";
import { ConfirmSheet } from "../components/ConfirmSheet";
import { PromoField } from "../components/PromoField";
import { RecipientField } from "../components/RecipientField";
import { Button, Card, illustrationFor, Message, Money, ProductArt, Row, Skeleton, Tabs } from "../components/ui";
import { ApiError, createOrder, getCatalog, newIdempotencyKey, type Quote, type RecipientCheck } from "../lib/api";
import { findVariant, topupFor, variantLabel } from "../lib/catalog";
import { formatMoney } from "../lib/format";
import { haptics } from "../lib/haptics";
import { errorMessage, useT } from "../lib/i18n";
import { useMe } from "../lib/me";
import { navigate, type Route } from "../lib/router";
import { invalidate, useApi } from "../lib/useApi";
import s from "../styles/shop.module.css";

type Mode = "self" | "gift";

export default function Checkout({ route }: { route: Route }) {
  const t = useT();
  const toast = useToast();
  const { me, refresh } = useMe();
  const catalog = useApi("catalog", getCatalog);
  const variantId = Number(route.params.variantId);
  const ref = catalog.data ? findVariant(catalog.data, variantId) : undefined;

  const [mode, setMode] = useState<Mode>(route.query.get("gift") ? "gift" : "self");
  const [recipient, setRecipient] = useState<RecipientCheck | null>(null);
  const [promo, setPromo] = useState<{ code: string; quote: Quote } | null>(null);
  // One key per checkout attempt: kept for a network retry, replaced after the server says no.
  const [idempotencyKey, setIdempotencyKey] = useState(newIdempotencyKey);
  const [confirming, setConfirming] = useState(false);
  const [paying, setPaying] = useState(false);

  if (!ref) {
    return (
      <main className="page page--inner">
        {catalog.error && !catalog.data ? (
          <ErrorCard error={catalog.error} onRetry={() => void catalog.reload()} />
        ) : catalog.data ? (
          <Message
            title={t("checkout.unavailable")}
            action={<Button onClick={() => navigate("/catalog", { replace: true })}>{t("home.hero_cta")}</Button>}
          />
        ) : (
          <>
            <Skeleton height={96} radius={20} />
            <Skeleton height={44} radius={14} />
            <Skeleton height={160} radius={20} />
          </>
        )}
      </main>
    );
  }

  const kind = illustrationFor(ref.category.slug);
  const subtotal = promo?.quote.subtotal ?? ref.variant.price;
  const discount = promo?.quote.discount ?? 0;
  const total = promo?.quote.total ?? ref.variant.price;
  const need = Math.max(0, total - me.balance);
  const recipientReady = mode === "self" || (recipient !== null && recipient.status !== "invalid");
  const recipientName = mode === "gift" && recipient?.username ? `@${recipient.username}` : null;

  const pay = async () => {
    setPaying(true);
    try {
      const order = await createOrder({
        variant_id: ref.variant.id,
        recipient_username: recipientName,
        promo_code: promo?.code ?? null,
        idempotency_key: idempotencyKey,
      });
      haptics.success();
      invalidate("orders");
      invalidate("wallet");
      void refresh();
      navigate(`/order/${order.id}?new=1`, { replace: true });
    } catch (err) {
      setConfirming(false);
      if (!(err instanceof ApiError && err.code === "network")) setIdempotencyKey(newIdempotencyKey());
      if (err instanceof ApiError && err.status === 402) await refresh(); // the button turns into "top up"
      toast(errorMessage(t, err), "error");
    } finally {
      setPaying(false);
    }
  };

  let action;
  if (!recipientReady) {
    action = (
      <>
        <Button block disabled>
          {t("checkout.pay")}
        </Button>
        <p className="muted" style={{ textAlign: "center", fontSize: 12, marginTop: 6 }}>{t("checkout.check_first")}</p>
      </>
    );
  } else if (need > 0) {
    const amount = topupFor(need, me.topup.min);
    action = (
      <Button block onClick={() => navigate(`/topup?amount=${amount}`)}>
        {t("checkout.topup_need", { amount: formatMoney(amount) })}
      </Button>
    );
  } else {
    action = (
      <Button block onClick={() => setConfirming(true)}>
        {t("checkout.pay")} · {formatMoney(total)}
      </Button>
    );
  }

  return (
    <main className="page page--inner">
      <h1>{t("checkout.title")}</h1>

      <Card className={s.product}>
        <ProductArt image={ref.variant.image} kind={kind} size={64} />
        <div className={s.productBody}>
          <h2>{variantLabel(ref, t)}</h2>
          {ref.product.description && <p className="muted">{ref.product.description}</p>}
        </div>
      </Card>

      <section className="section">
        <h2>{t("checkout.for_whom")}</h2>
        <Tabs
          label={t("checkout.for_whom")}
          items={[
            {
              value: "self" as Mode,
              label: (
                <>
                  <User size={16} aria-hidden /> {t("checkout.self")}
                </>
              ),
            },
            {
              value: "gift" as Mode,
              label: (
                <>
                  <Gift size={16} aria-hidden /> {t("checkout.gift")}
                </>
              ),
            },
          ]}
          value={mode}
          onChange={setMode}
        />
        {mode === "gift" && <RecipientField result={recipient} onResult={setRecipient} />}
      </section>

      <Card>
        <PromoField variantId={ref.variant.id} applied={promo} onApplied={setPromo} />
      </Card>

      <Card className={s.totals}>
        <Row label={t("checkout.subtotal")}>
          <Money value={subtotal} />
        </Row>
        {discount > 0 && (
          <Row label={t("checkout.discount")}>
            <span className={s.discount}>
              −<Money value={discount} />
            </span>
          </Row>
        )}
        <div className={s.totalRow}>
          <span>{t("checkout.total")}</span>
          <Money value={total} gold />
        </div>
        <Row label={t("checkout.balance")}>
          <Money value={me.balance} />
        </Row>
        <Row label={t("checkout.after")}>
          {need > 0 ? (
            <span className={s.short}>
              −<Money value={need} />
            </span>
          ) : (
            <Money value={me.balance - total} />
          )}
        </Row>
      </Card>

      <StickyBar>{action}</StickyBar>

      <ConfirmSheet
        open={confirming}
        kind={kind}
        item={variantLabel(ref, t)}
        recipient={recipientName}
        amount={total}
        busy={paying}
        onConfirm={() => void pay()}
        onClose={() => setConfirming(false)}
      />
    </main>
  );
}

import { CreditCard, Smartphone, WalletCards } from "lucide-react";
import { useState } from "react";

import { useToast } from "../components/chrome";
import { Button, Card, Field, Message } from "../components/ui";
import { createTopup, type TopupMethod } from "../lib/api";
import { formatMoney, groupDigits, parseAmount } from "../lib/format";
import { errorMessage, useT } from "../lib/i18n";
import { useMe } from "../lib/me";
import { navigate, type Route } from "../lib/router";
import { openLink } from "../lib/telegram";
import { invalidate } from "../lib/useApi";
import s from "../styles/money.module.css";
import shop from "../styles/shop.module.css";

const METHOD_ICON: Record<TopupMethod, typeof CreditCard> = {
  CARD_TRANSFER: CreditCard,
  PAYME: Smartphone,
  CLICK: WalletCards,
};

export default function Topup({ route }: { route: Route }) {
  const t = useT();
  const toast = useToast();
  const { me } = useMe();
  const { min, max, presets, methods } = me.topup;

  const suggested = parseAmount(route.query.get("amount") ?? "");
  const [raw, setRaw] = useState(() =>
    Number.isFinite(suggested) ? String(Math.min(max, Math.max(min, suggested))) : "",
  );
  const [method, setMethod] = useState<TopupMethod | undefined>(methods[0]);
  const [busy, setBusy] = useState(false);

  const amount = parseAmount(raw);
  const valid = Number.isFinite(amount) && amount >= min && amount <= max;
  const showError = raw !== "" && !valid;

  if (!methods.length) {
    return (
      <main className="page page--inner">
        <h1>{t("topup.title")}</h1>
        <Message icon={<CreditCard size={28} aria-hidden />} text={t("topup.no_methods")} />
      </main>
    );
  }

  const submit = async () => {
    if (!valid || !method) return;
    setBusy(true);
    try {
      const topup = await createTopup({ amount, method });
      invalidate("wallet");
      if (topup.instructions?.kind === "redirect" && topup.instructions.url) openLink(topup.instructions.url);
      navigate(`/topup/${topup.id}`, { replace: true });
    } catch (err) {
      toast(errorMessage(t, err), "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="page page--inner">
      <h1>{t("topup.title")}</h1>

      <section className="section">
        <h2>{t("topup.amount")}</h2>
        <div className={s.presets} style={{ gridTemplateColumns: `repeat(${presets.length % 3 === 0 ? 3 : 2}, 1fr)` }}>
          {presets.map((preset) => (
            <button
              key={preset}
              type="button"
              className={`${s.preset} ${amount === preset ? s.presetActive : ""}`}
              aria-pressed={amount === preset}
              onClick={() => setRaw(String(preset))}
            >
              {groupDigits(preset)}
            </button>
          ))}
        </div>
        <Field
          label={t("topup.custom")}
          className={s.amountInput}
          inputMode="numeric"
          autoComplete="off"
          placeholder={groupDigits(min)}
          value={raw ? groupDigits(amount) : ""}
          onChange={(e) => setRaw(e.target.value.replace(/[^\d]/g, "").slice(0, 10))}
          trailing={<span className="muted">so'm</span>}
        />
        {showError ? (
          <div className={s.error} role="alert">
            {t("topup.invalid_amount", { min: formatMoney(min), max: formatMoney(max) })}
          </div>
        ) : (
          <div className="muted" style={{ fontSize: 13 }}>
            {t("topup.limits", { min: formatMoney(min), max: formatMoney(max) })}
          </div>
        )}
      </section>

      <section className="section">
        <h2>{t("topup.method")}</h2>
        {methods.map((m) => {
          const Icon = METHOD_ICON[m];
          return (
            <Card key={m} className={s.method} selected={method === m} onClick={() => setMethod(m)} ariaLabel={t(`method.${m}`)}>
              <span className={s.methodIcon}>
                <Icon size={22} aria-hidden />
              </span>
              <span className={s.methodBody}>
                <strong>{t(`method.${m}`)}</strong>
                <span>{t(`method.${m}_hint`)}</span>
                {m === "CARD_TRANSFER" && (
                  <span className={s.brands}>
                    {t("card.brands")
                      .split(" · ")
                      .map((brand) => (
                        <span key={brand} className={s.brand}>
                          {brand}
                        </span>
                      ))}
                  </span>
                )}
              </span>
              <span className={`${s.radio} ${method === m ? s.radioOn : ""}`} aria-hidden />
            </Card>
          );
        })}
      </section>

      <div className={shop.sticky}>
        <div>
          <Button block loading={busy} disabled={!valid || !method} onClick={() => void submit()}>
            {t("topup.continue")}
            {valid ? ` · ${formatMoney(amount)}` : ""}
          </Button>
        </div>
      </div>
    </main>
  );
}

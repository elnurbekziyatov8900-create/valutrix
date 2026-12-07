/** Promo code: "Qo'llash" asks the server for a quote; shows the discount or the reason it failed. */

import { TicketPercent, X } from "lucide-react";
import { useState } from "react";

import { quote as fetchQuote, type Quote } from "../lib/api";
import { groupDigits } from "../lib/format";
import { haptics } from "../lib/haptics";
import { errorMessage, useT } from "../lib/i18n";
import s from "./shop.module.css";
import { Button, Field } from "./ui";

export function PromoField({
  variantId,
  applied,
  onApplied,
}: {
  variantId: number;
  /** The code currently applied, with the server's quote for it. */
  applied: { code: string; quote: Quote } | null;
  onApplied: (value: { code: string; quote: Quote } | null) => void;
}) {
  const t = useT();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const apply = async () => {
    const trimmed = code.trim();
    if (!trimmed) return;
    setBusy(true);
    setError(null);
    try {
      const q = await fetchQuote({ variant_id: variantId, promo_code: trimmed });
      if (q.promo.ok) {
        haptics.success();
        onApplied({ code: trimmed, quote: q });
      } else {
        haptics.error();
        setError(q.promo.message ?? t("error.generic"));
      }
    } catch (err) {
      setError(errorMessage(t, err));
    } finally {
      setBusy(false);
    }
  };

  if (applied) {
    const pct = applied.quote.subtotal ? Math.round((applied.quote.discount / applied.quote.subtotal) * 100) : 0;
    return (
      <div className={s.promoOk} role="status">
        <span>
          <TicketPercent size={16} aria-hidden /> {applied.code.toUpperCase()} · {t("checkout.discount")} −
          {groupDigits(applied.quote.discount)} so'm{pct > 0 ? ` (${pct}%)` : ""}
        </span>
        <Button variant="ghost" size="small" icon={<X size={16} aria-hidden />} onClick={() => onApplied(null)}>
          {t("checkout.remove")}
        </Button>
      </div>
    );
  }

  return (
    <div className="section">
      <div className={s.inline}>
        <Field
          label={t("checkout.promo")}
          placeholder={t("checkout.promo_placeholder")}
          value={code}
          autoCapitalize="characters"
          autoCorrect="off"
          spellCheck={false}
          maxLength={32}
          onChange={(e) => {
            setCode(e.target.value);
            setError(null);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") void apply();
          }}
        />
        <Button variant="secondary" loading={busy} disabled={!code.trim()} onClick={() => void apply()}>
          {t("checkout.apply")}
        </Button>
      </div>
      {error && (
        <div className={s.promoError} role="alert">
          {error}
        </div>
      )}
    </div>
  );
}

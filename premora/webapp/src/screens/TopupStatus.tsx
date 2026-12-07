import { Check, ExternalLink, Hourglass, Loader2, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { ErrorCard, useToast } from "../components/chrome";
import { CopyField, Countdown, ReceiptPicker } from "../components/topup";
import { Button, Card, Label, Money, Skeleton } from "../components/ui";
import { cancelTopup, getTopup, uploadReceipt, type Topup } from "../lib/api";
import { formatMoney, groupDigits } from "../lib/format";
import { haptics } from "../lib/haptics";
import { errorMessage, useT } from "../lib/i18n";
import { useMe } from "../lib/me";
import { navigate, type Route } from "../lib/router";
import { openLink } from "../lib/telegram";
import { invalidate, useApi } from "../lib/useApi";
import s from "../styles/money.module.css";

const POLL_MS = 5000;

export default function TopupStatus({ route }: { route: Route }) {
  const t = useT();
  const toast = useToast();
  const { refresh } = useMe();
  const id = route.params.id ?? "";
  const topup = useApi(`topup:${id}`, () => getTopup(id));
  const [busy, setBusy] = useState<"upload" | "cancel" | null>(null);
  const status = topup.data?.status;

  useEffect(() => {
    if (status !== "pending" && status !== "review") return;
    const timer = window.setInterval(() => void topup.reload(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [status, topup.reload]);

  useEffect(() => {
    if (status !== "succeeded") return;
    haptics.success();
    invalidate("wallet");
    void refresh();
  }, [status, refresh]);

  const onExpire = useCallback(() => void topup.reload(), [topup.reload]);

  const run = async (kind: "upload" | "cancel", action: () => Promise<Topup>) => {
    setBusy(kind);
    try {
      topup.setData(await action());
      if (kind === "upload") haptics.success();
    } catch (err) {
      toast(errorMessage(t, err), "error");
    } finally {
      setBusy(null);
    }
  };

  if (!topup.data) {
    return (
      <main className="page page--inner">
        {topup.error ? (
          <ErrorCard error={topup.error} onRetry={() => void topup.reload()} />
        ) : (
          <>
            <Skeleton height={40} width="60%" />
            <Skeleton height={260} radius={20} />
          </>
        )}
      </main>
    );
  }

  const data = topup.data;
  const instructions = data.instructions;

  if (data.status === "succeeded") {
    return (
      <main className="page page--inner">
        <div className={s.state}>
          <span className={`${s.stateIcon} ${s.stateSuccess}`}>
            <Check size={38} strokeWidth={3} aria-hidden />
          </span>
          <h1>{t("topup.succeeded")}</h1>
          <Money className={s.bigMoney} value={data.amount} gold sign animate />
          <p className="muted">{t("topup.succeeded_text", { amount: formatMoney(data.amount) })}</p>
        </div>
        <Button block onClick={() => navigate("/wallet", { replace: true })}>
          {t("wallet.title")}
        </Button>
      </main>
    );
  }

  if (data.status === "cancelled") {
    return (
      <main className="page page--inner">
        <div className={s.state}>
          <span className={`${s.stateIcon} ${s.stateCancelled}`}>
            <X size={36} strokeWidth={3} aria-hidden />
          </span>
          <h1>{t("topup.cancelled")}</h1>
          {data.cancel_reason && <p className="muted">{t("topup.reason", { reason: data.cancel_reason })}</p>}
        </div>
        <Button block onClick={() => navigate(`/topup?amount=${data.amount}`, { replace: true })}>
          {t("topup.new")}
        </Button>
      </main>
    );
  }

  if (data.status === "review") {
    return (
      <main className="page page--inner">
        <div className={s.state}>
          <span className={`${s.stateIcon} ${s.stateReview}`}>
            <Hourglass size={34} aria-hidden />
          </span>
          <h1>{t("topup.review")}</h1>
          <Money className={s.bigMoney} value={data.amount} />
          <p className="muted">{t("topup.review_text")}</p>
        </div>
        <Button variant="secondary" block onClick={() => navigate("/wallet", { replace: true })}>
          {t("wallet.title")}
        </Button>
      </main>
    );
  }

  // pending
  if (instructions?.kind === "redirect") {
    const method = t(`method.${data.method}`);
    return (
      <main className="page page--inner">
        <div className={s.state}>
          <span className={`${s.stateIcon} ${s.stateReview}`}>
            <Loader2 size={34} aria-hidden />
          </span>
          <h1>{t("topup.waiting")}</h1>
          <Money className={s.bigMoney} value={data.amount} />
          <p className="muted">{t("topup.redirect_text")}</p>
        </div>
        <div className={s.actions}>
          {instructions.url && (
            <Button block icon={<ExternalLink size={18} aria-hidden />} onClick={() => openLink(instructions.url ?? "")}>
              {t("topup.redirect", { method })}
            </Button>
          )}
          <Button
            variant="ghost"
            block
            loading={busy === "cancel"}
            onClick={() => void run("cancel", () => cancelTopup(data.id))}
          >
            {t("topup.cancel")}
          </Button>
        </div>
      </main>
    );
  }

  const cancelButton = (
    <Button
      variant="ghost"
      block
      loading={busy === "cancel"}
      disabled={busy === "upload"}
      onClick={() => void run("cancel", () => cancelTopup(data.id))}
    >
      {t("topup.cancel")}
    </Button>
  );
  const footer = (
    <p className="muted" style={{ fontSize: 12, textAlign: "center" }}>
      #{data.id} · {groupDigits(data.amount)} so'm
    </p>
  );

  if (instructions?.kind === "click_qr") {
    const amount = formatMoney(data.amount);
    const steps = [
      t("clickqr.step1"),
      t("clickqr.step2", { amount }),
      t("clickqr.step3"),
      t("card.step3"),
    ];
    return (
      <main className="page page--inner">
        <div className="section">
          <h1>{t("method.CLICK_QR")}</h1>
          <div>
            <Countdown until={instructions.expires_at ?? data.expires_at} onExpire={onExpire} />
          </div>
        </div>

        <Card>
          <ol className={s.steps}>
            {steps.map((step, i) => (
              <li key={step}>
                <span className={s.stepNo}>{i + 1}</span>
                <span>{step}</span>
              </li>
            ))}
          </ol>
        </Card>

        <section className="section">
          <Label>{t("card.amount")}</Label>
          <CopyField display={amount} value={String(data.amount)} label={t("card.amount")} />
          <div className="muted" style={{ fontSize: 13 }}>
            {t("clickqr.exact")}
          </div>
        </section>

        <div className={s.actions}>
          {instructions.url && (
            <Button block icon={<ExternalLink size={18} aria-hidden />} onClick={() => openLink(instructions.url ?? "")}>
              {t("clickqr.pay")}
            </Button>
          )}
          <ReceiptPicker
            variant="secondary"
            busy={busy === "upload"}
            onPick={(file) => void run("upload", () => uploadReceipt(data.id, file))}
          />
          {cancelButton}
        </div>
        {footer}
      </main>
    );
  }

  return (
    <main className="page page--inner">
      <div className="section">
        <h1>{t("method.CARD_TRANSFER")}</h1>
        <div>
          <Countdown until={instructions?.expires_at ?? data.expires_at} onExpire={onExpire} />
        </div>
      </div>

      <Card>
        <ol className={s.steps}>
          <li>
            <span className={s.stepNo}>1</span>
            <span>{t("card.step1", { amount: formatMoney(data.amount) })}</span>
          </li>
          <li>
            <span className={s.stepNo}>2</span>
            <span>{t("card.step2")}</span>
          </li>
          <li>
            <span className={s.stepNo}>3</span>
            <span>{t("card.step3")}</span>
          </li>
        </ol>
      </Card>

      <section className="section">
        <Label>{t("card.amount")}</Label>
        <CopyField display={formatMoney(data.amount)} value={String(data.amount)} label={t("card.amount")} />
      </section>

      {(instructions?.cards ?? []).map((card) => (
        <section key={card.number} className="section">
          <Label>{card.label}</Label>
          <CopyField display={card.number} value={card.number.replace(/\s+/g, "")} label={card.label} />
          <div className="muted" style={{ fontSize: 13 }}>
            {t("card.holder")}: <strong style={{ color: "var(--text)" }}>{card.holder}</strong>
          </div>
        </section>
      ))}

      <div className={s.actions}>
        <ReceiptPicker busy={busy === "upload"} onPick={(file) => void run("upload", () => uploadReceipt(data.id, file))} />
        {cancelButton}
      </div>
      {footer}
    </main>
  );
}

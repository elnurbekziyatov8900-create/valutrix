import { ArrowDownLeft, ArrowUpRight, Plus, ReceiptText } from "lucide-react";
import { useEffect } from "react";

import { ErrorCard } from "../components/chrome";
import { Button, Card, Message, Money, Skeleton } from "../components/ui";
import { getWallet } from "../lib/api";
import { formatDate } from "../lib/format";
import { useLang, useT } from "../lib/i18n";
import { useMe } from "../lib/me";
import { navigate } from "../lib/router";
import { useApi } from "../lib/useApi";
import s from "../styles/money.module.css";

export default function Wallet() {
  const t = useT();
  const lang = useLang();
  const { me, update } = useMe();
  const wallet = useApi("wallet", getWallet);
  const balance = wallet.data?.balance ?? me.balance;

  // Keep the header balance (/me) in step with the wallet.
  useEffect(() => {
    if (wallet.data && wallet.data.balance !== me.balance) update({ ...me, balance: wallet.data.balance });
  }, [wallet.data, me, update]);

  return (
    <main className="page">
      <h1>{t("wallet.title")}</h1>

      <section className={s.balanceCard} aria-label={t("wallet.balance")}>
        <div className={s.cardTop}>
          <span className={`${s.wordmark} gold-text`}>PREMORA</span>
          <span className={s.chip} aria-hidden />
        </div>
        <div>
          <div className={s.cardLabel}>{t("wallet.balance")}</div>
          <Money className={s.cardAmount} value={balance} animate />
        </div>
        <div className={s.cardHolder}>
          <span>{me.first_name ?? (me.username ? `@${me.username}` : "")}</span>
          <span>UZS</span>
        </div>
      </section>

      <Button block icon={<Plus size={18} aria-hidden />} onClick={() => navigate("/topup")}>
        {t("wallet.topup")}
      </Button>

      <section className="section">
        <h2>{t("wallet.history")}</h2>
        {wallet.data ? (
          wallet.data.transactions.length ? (
            <Card>
              {wallet.data.transactions.map((tx) => {
                const credit = tx.delta > 0;
                return (
                  <div key={tx.id} className={`${s.tx} ${credit ? s.txCredit : ""}`}>
                    <span className={s.txIcon}>
                      {credit ? <ArrowDownLeft size={18} aria-hidden /> : <ArrowUpRight size={18} aria-hidden />}
                    </span>
                    <span className={s.txMain}>
                      <strong>{t(`tx.${tx.type}`)}</strong>
                      <span>{formatDate(tx.created_at, lang)}</span>
                    </span>
                    <Money className={s.txAmount} value={tx.delta} sign />
                  </div>
                );
              })}
            </Card>
          ) : (
            <Message icon={<ReceiptText size={28} aria-hidden />} text={t("wallet.empty")} />
          )
        ) : wallet.error ? (
          <ErrorCard error={wallet.error} onRetry={() => void wallet.reload()} />
        ) : (
          <Skeleton height={180} radius={20} />
        )}
      </section>
    </main>
  );
}

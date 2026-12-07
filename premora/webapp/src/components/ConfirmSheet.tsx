/** Last look before money leaves the wallet. */

import { useT } from "../lib/i18n";
import { formatMoney } from "../lib/format";
import { Sheet } from "./chrome";
import s from "./shop.module.css";
import { Button, Illustration, type IllustrationKind } from "./ui";

export function ConfirmSheet({
  open,
  kind,
  item,
  recipient,
  amount,
  busy,
  onConfirm,
  onClose,
}: {
  open: boolean;
  kind: IllustrationKind;
  item: string;
  recipient: string | null;
  amount: number;
  busy: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const t = useT();
  return (
    <Sheet open={open} title={t("checkout.confirm_title")} onClose={busy ? () => undefined : onClose}>
      <div className={s.confirmSummary}>
        <Illustration kind={kind} size={48} />
        <p>
          {t("checkout.confirm_text", {
            recipient: recipient ?? t("checkout.confirm_self"),
            item,
            amount: formatMoney(amount),
          })}
        </p>
      </div>
      <div className={s.confirmActions}>
        <Button variant="secondary" disabled={busy} onClick={onClose}>
          {t("common.cancel")}
        </Button>
        <Button loading={busy} onClick={onConfirm}>
          {busy ? t("checkout.paying") : t("checkout.confirm_yes")}
        </Button>
      </div>
    </Sheet>
  );
}

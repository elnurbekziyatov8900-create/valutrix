/** Gift recipient: username input + "Tekshirish" → a verified / unverified / invalid chip. */

import { AlertTriangle, BadgeCheck, XCircle } from "lucide-react";
import { useEffect, useState } from "react";

import { checkRecipient, recipientAvatarUrl, type RecipientCheck } from "../lib/api";
import { normalizeUsername } from "../lib/format";
import { haptics } from "../lib/haptics";
import { errorMessage, useT } from "../lib/i18n";
import { initData } from "../lib/telegram";
import s from "./shop.module.css";
import { useToast } from "./chrome";
import { Button, Field } from "./ui";

/** The avatar endpoint needs the auth header, so fetch it into a blob URL. */
function useAvatar(username: string | null, enabled: boolean): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!username || !enabled) return;
    let objectUrl: string | null = null;
    let cancelled = false;
    fetch(recipientAvatarUrl(username), { headers: { Authorization: `tma ${initData()}` } })
      .then((r) => (r.ok ? r.blob() : null))
      .then((blob) => {
        if (!blob || cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      setUrl(null);
    };
  }, [username, enabled]);
  return url;
}

export function RecipientField({
  result,
  onResult,
}: {
  result: RecipientCheck | null;
  onResult: (result: RecipientCheck | null) => void;
}) {
  const t = useT();
  const toast = useToast();
  const [value, setValue] = useState(result?.username ? `@${result.username}` : "");
  const [checking, setChecking] = useState(false);
  const avatar = useAvatar(result?.username ?? null, result?.status === "verified" && result.has_avatar);

  const check = async () => {
    const username = normalizeUsername(value);
    if (!username) return;
    setValue(username);
    setChecking(true);
    try {
      const res = await checkRecipient(username);
      onResult(res);
      if (res.status === "verified") haptics.success();
      else if (res.status === "unverified") haptics.warning();
      else haptics.error();
    } catch (err) {
      toast(errorMessage(t, err), "error");
    } finally {
      setChecking(false);
    }
  };

  const shown = result?.username ? `@${result.username}` : normalizeUsername(value);
  return (
    <div className="section">
      <div className={s.inline}>
        <Field
          label={t("checkout.username")}
          placeholder={t("checkout.username_placeholder")}
          value={value}
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
          inputMode="text"
          enterKeyHint="go"
          maxLength={40}
          onChange={(e) => {
            setValue(e.target.value);
            if (result) onResult(null);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") void check();
          }}
        />
        <Button variant="secondary" loading={checking} disabled={!normalizeUsername(value)} onClick={() => void check()}>
          {t("checkout.check")}
        </Button>
      </div>
      {result?.status === "verified" && (
        <div className={`${s.chip} ${s.chipVerified}`} role="status">
          <span className={s.chipIcon}>
            {avatar ? <img src={avatar} alt="" /> : (result.display_name ?? result.username ?? "?").slice(0, 1).toUpperCase()}
          </span>
          <span className={s.chipBody}>
            <span className={s.chipTitle}>
              <BadgeCheck size={14} aria-hidden /> {t("recipient.verified")}
            </span>
            <span className="muted">{t("recipient.verified_text", { name: result.display_name ?? shown })}</span>
          </span>
        </div>
      )}
      {result?.status === "unverified" && (
        <div className={`${s.chip} ${s.chipUnverified}`} role="status">
          <span className={s.chipIcon}>
            <AlertTriangle size={20} aria-hidden />
          </span>
          <span className={s.chipBody}>
            <span className={s.chipTitle}>{t("recipient.unverified")}</span>
            <span className="muted">{t("recipient.unverified_text", { username: shown })}</span>
          </span>
        </div>
      )}
      {result?.status === "invalid" && (
        <div className={`${s.chip} ${s.chipInvalid}`} role="alert">
          <span className={s.chipIcon}>
            <XCircle size={20} aria-hidden />
          </span>
          <span className={s.chipBody}>
            <span className={s.chipTitle}>{t("recipient.invalid")}</span>
            <span className="muted">{t("recipient.invalid_text")}</span>
          </span>
        </div>
      )}
    </div>
  );
}

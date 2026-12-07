import { ChevronRight, FileText, Languages, LifeBuoy, Package } from "lucide-react";
import { useState } from "react";

import { Sheet, useToast } from "../components/chrome";
import { Card, Tabs } from "../components/ui";
import { setLanguage, type Language } from "../lib/api";
import { errorMessage, LANGUAGES, resolveLanguage, useT } from "../lib/i18n";
import { haptics } from "../lib/haptics";
import { useMe } from "../lib/me";
import { navigate } from "../lib/router";
import { openTelegramLink, telegramUser } from "../lib/telegram";
import { invalidate } from "../lib/useApi";
import s from "../styles/money.module.css";

const VERSION = import.meta.env.VITE_APP_VERSION ?? "dev";

export default function Profile() {
  const t = useT();
  const toast = useToast();
  const { me, update } = useMe();
  const [termsOpen, setTermsOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const name = me.first_name ?? telegramUser()?.first_name ?? me.username ?? "PREMORA";
  const lang = resolveLanguage(me.language);

  const changeLanguage = async (code: Language) => {
    if (code === lang || saving) return;
    setSaving(true);
    try {
      update(await setLanguage(code)); // the whole app re-renders in the new language
      invalidate("catalog");
      haptics.success();
    } catch (err) {
      toast(errorMessage(t, err), "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <main className="page">
      <h1>{t("profile.title")}</h1>
      <header className={s.profileHead}>
        <span className={s.profileAvatar} aria-hidden>
          {name.slice(0, 1).toUpperCase()}
        </span>
        <div>
          <h2>{name}</h2>
          {me.username && <p className="muted">@{me.username}</p>}
        </div>
      </header>

      <section className="section">
        <h2>
          <Languages size={18} aria-hidden style={{ verticalAlign: "-3px" }} /> {t("profile.language")}
        </h2>
        <Tabs
          label={t("profile.language")}
          items={LANGUAGES.map((l) => ({ value: l.code, label: l.name }))}
          value={lang}
          onChange={(code) => void changeLanguage(code)}
        />
      </section>

      <Card className={s.menu}>
        <button type="button" className={s.menuItem} onClick={() => navigate("/orders")}>
          <Package size={20} aria-hidden />
          <span className={s.menuText}>{t("profile.orders")}</span>
          <ChevronRight size={18} className="muted" aria-hidden />
        </button>
        <button
          type="button"
          className={s.menuItem}
          onClick={() => openTelegramLink(`https://t.me/${me.bot_username}?start=support`)}
        >
          <LifeBuoy size={20} aria-hidden />
          <span className={s.menuText}>
            {t("profile.support")}
            <span>{t("profile.support_hint")}</span>
          </span>
          <ChevronRight size={18} className="muted" aria-hidden />
        </button>
        <button type="button" className={s.menuItem} onClick={() => setTermsOpen(true)}>
          <FileText size={20} aria-hidden />
          <span className={s.menuText}>{t("profile.terms")}</span>
          <ChevronRight size={18} className="muted" aria-hidden />
        </button>
      </Card>

      <p className={s.version}>
        PREMORA · {t("profile.version")} {VERSION}
      </p>

      <Sheet open={termsOpen} title={t("profile.terms")} onClose={() => setTermsOpen(false)}>
        <p style={{ lineHeight: 1.6 }}>{t("terms.text")}</p>
      </Sheet>
    </main>
  );
}

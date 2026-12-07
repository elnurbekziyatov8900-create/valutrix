import { createContext, createElement, useCallback, useContext, useMemo, type ReactNode } from "react";

import en from "../i18n/en";
import ru from "../i18n/ru";
import uz, { type MessageKey, type Messages } from "../i18n/uz";
import type { Language } from "./api";
import { telegramLanguage } from "./telegram";

const DICTIONARIES: Record<Language, Messages> = { uz, ru, en };
export const LANGUAGES: Array<{ code: Language; name: string }> = [
  { code: "uz", name: "O'zbekcha" },
  { code: "ru", name: "Русский" },
  { code: "en", name: "English" },
];

export function resolveLanguage(preferred?: string | null): Language {
  const code = (preferred ?? telegramLanguage() ?? "uz").slice(0, 2).toLowerCase();
  return code === "ru" || code === "en" || code === "uz" ? code : "uz";
}

export type Translate = (key: MessageKey, vars?: Record<string, string | number>) => string;

function translate(lang: Language, key: MessageKey, vars?: Record<string, string | number>): string {
  const template = DICTIONARIES[lang][key] ?? uz[key] ?? key;
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (_, name: string) =>
    vars[name] !== undefined ? String(vars[name]) : `{${name}}`,
  );
}

interface I18nValue {
  lang: Language;
  t: Translate;
}

const I18nContext = createContext<I18nValue>({
  lang: "uz",
  t: (key, vars) => translate("uz", key, vars),
});

export function I18nProvider({ lang, children }: { lang: Language; children: ReactNode }) {
  const t = useCallback<Translate>((key, vars) => translate(lang, key, vars), [lang]);
  const value = useMemo(() => ({ lang, t }), [lang, t]);
  return createElement(I18nContext.Provider, { value }, children);
}

export function useT(): Translate {
  return useContext(I18nContext).t;
}

export function useLang(): Language {
  return useContext(I18nContext).lang;
}

/** A user-facing message for any thrown error (API errors carry a translated message). */
export function errorMessage(t: Translate, error: unknown): string {
  const e = error as { status?: number; code?: string; message?: string } | null;
  if (!e) return t("error.generic");
  if (e.code === "network") return t("error.network");
  if (e.status === 401) return t("error.session");
  if (e.code === "banned") return t("error.banned");
  if (e.code === "maintenance") return t("error.maintenance");
  if (e.code === "rate_limited") return t("error.rate_limited");
  if (e.message && e.message !== e.code) return e.message;
  return t("error.generic");
}

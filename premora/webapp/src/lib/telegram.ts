/** Thin, typed wrapper over Telegram's WebApp object (loaded by telegram-web-app.js). */

type Inset = { top: number; bottom: number; left: number; right: number };

export interface TelegramWebApp {
  initData: string;
  initDataUnsafe: {
    user?: { id: number; first_name?: string; username?: string; language_code?: string; photo_url?: string };
    start_param?: string;
  };
  version: string;
  platform: string;
  colorScheme: "light" | "dark";
  safeAreaInset?: Inset;
  contentSafeAreaInset?: Inset;
  ready(): void;
  expand(): void;
  close(): void;
  isVersionAtLeast(version: string): boolean;
  setHeaderColor(color: string): void;
  setBackgroundColor(color: string): void;
  setBottomBarColor?(color: string): void;
  onEvent(event: string, handler: () => void): void;
  offEvent(event: string, handler: () => void): void;
  openLink(url: string, options?: { try_instant_view?: boolean }): void;
  openTelegramLink(url: string): void;
  showConfirm?(message: string, callback: (ok: boolean) => void): void;
  BackButton: {
    isVisible: boolean;
    show(): void;
    hide(): void;
    onClick(cb: () => void): void;
    offClick(cb: () => void): void;
  };
  HapticFeedback?: {
    impactOccurred(style: "light" | "medium" | "heavy" | "rigid" | "soft"): void;
    notificationOccurred(type: "error" | "success" | "warning"): void;
    selectionChanged(): void;
  };
  disableVerticalSwipes?(): void;
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

export const BOT_USERNAME = "stars_uzsbot";

export function tg(): TelegramWebApp | undefined {
  return window.Telegram?.WebApp;
}

export function initData(): string {
  return tg()?.initData ?? "";
}

export function isInTelegram(): boolean {
  return initData().length > 0;
}

export function telegramLanguage(): string | undefined {
  return tg()?.initDataUnsafe.user?.language_code;
}

export function telegramUser() {
  return tg()?.initDataUnsafe.user;
}

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function applyTheme(app: TelegramWebApp): void {
  const theme = app.colorScheme === "light" ? "light" : "dark";
  document.documentElement.dataset.theme = theme;
  const bg = cssVar("--bg") || (theme === "light" ? "#FAF7F2" : "#0A0A10");
  if (app.isVersionAtLeast("6.1")) {
    app.setHeaderColor(bg);
    app.setBackgroundColor(bg);
  }
  if (app.isVersionAtLeast("7.10")) app.setBottomBarColor?.(bg);
}

function applySafeArea(app: TelegramWebApp): void {
  const root = document.documentElement.style;
  const device = app.safeAreaInset ?? { top: 0, bottom: 0, left: 0, right: 0 };
  const content = app.contentSafeAreaInset ?? { top: 0, bottom: 0, left: 0, right: 0 };
  root.setProperty("--safe-top", `${device.top + content.top}px`);
  root.setProperty("--safe-bottom", `${device.bottom + content.bottom}px`);
}

/** Call once at start-up: tells Telegram we are ready and adapts colours and safe areas. */
export function setupChrome(): void {
  const app = tg();
  if (!app) return;
  app.ready();
  app.expand();
  if (app.isVersionAtLeast("7.7")) app.disableVerticalSwipes?.();
  applyTheme(app);
  applySafeArea(app);
  app.onEvent("themeChanged", () => applyTheme(app));
  app.onEvent("safeAreaChanged", () => applySafeArea(app));
  app.onEvent("contentSafeAreaChanged", () => applySafeArea(app));
}

let currentBack: (() => void) | null = null;

/** Shows Telegram's back button with ``onBack`` as its action, or hides it with ``null``. */
export function backButton(onBack: (() => void) | null): void {
  const app = tg();
  if (!app || !app.isVersionAtLeast("6.1")) return;
  if (currentBack) app.BackButton.offClick(currentBack);
  currentBack = onBack;
  if (onBack) {
    app.BackButton.onClick(onBack);
    app.BackButton.show();
  } else {
    app.BackButton.hide();
  }
}

export function openTelegramLink(url: string): void {
  const app = tg();
  if (app) app.openTelegramLink(url);
  else window.open(url, "_blank", "noopener");
}

export function openLink(url: string): void {
  const app = tg();
  if (app) app.openLink(url);
  else window.open(url, "_blank", "noopener");
}

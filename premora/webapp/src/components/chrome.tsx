/** App chrome: tab bar, bottom sheet, toasts, confetti, the "open in Telegram" gate. */

import { CheckCircle2, Home, Info, LayoutGrid, User, Wallet, X, XCircle } from "lucide-react";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

import { errorMessage, useT } from "../lib/i18n";
import { haptics } from "../lib/haptics";
import { navigate, type RouteName } from "../lib/router";
import { winterOn } from "../lib/season";
import { BOT_USERNAME } from "../lib/telegram";
import s from "./chrome.module.css";
import { Button, Illustration, Message } from "./ui";

/* ---------- Tab bar ---------- */
const TABS: Array<{ route: RouteName; path: string; icon: typeof Home; label: "tab.home" | "tab.catalog" | "tab.wallet" | "tab.profile" }> = [
  { route: "home", path: "/", icon: Home, label: "tab.home" },
  { route: "catalog", path: "/catalog", icon: LayoutGrid, label: "tab.catalog" },
  { route: "wallet", path: "/wallet", icon: Wallet, label: "tab.wallet" },
  { route: "profile", path: "/profile", icon: User, label: "tab.profile" },
];

export function TabBar({ active }: { active: RouteName }) {
  const t = useT();
  return (
    <nav className={s.tabbar} aria-label="PREMORA">
      <div className={s.tabbarInner}>
        {TABS.map(({ route, path, icon: Icon, label }) => {
          const isActive = route === active;
          return (
            <button
              key={route}
              type="button"
              className={`${s.tabItem} ${isActive ? s.tabItemActive : ""}`}
              aria-current={isActive ? "page" : undefined}
              onClick={() => {
                if (!isActive) haptics.select();
                navigate(path, { replace: true });
              }}
            >
              <Icon size={22} strokeWidth={isActive ? 2.4 : 2} aria-hidden />
              {t(label)}
            </button>
          );
        })}
      </div>
    </nav>
  );
}

/* ---------- Bottom sheet ---------- */
export function Sheet({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title?: ReactNode;
  onClose: () => void;
  children: ReactNode;
}) {
  const t = useT();
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return createPortal(
    <div className={s.backdrop} onClick={onClose} role="presentation">
      <div className={s.sheet} role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <span className={s.grabber} aria-hidden />
        {title !== undefined && (
          <div className={s.sheetHead}>
            <h2>{title}</h2>
            <button type="button" className={s.iconButton} onClick={onClose} aria-label={t("common.close")}>
              <X size={18} />
            </button>
          </div>
        )}
        {children}
      </div>
    </div>,
    document.body,
  );
}

/** A bottom action bar that stays on screen (rendered at body level, outside page transforms). */
export function StickyBar({ children }: { children: ReactNode }) {
  return createPortal(
    <div className={s.sticky}>
      <div>{children}</div>
    </div>,
    document.body,
  );
}

/* ---------- Toasts ---------- */
type ToastKind = "success" | "error" | "info";
interface ToastItem {
  id: number;
  kind: ToastKind;
  text: string;
}

const ToastContext = createContext<(text: string, kind?: ToastKind) => void>(() => undefined);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const next = useRef(1);
  const show = useCallback((text: string, kind: ToastKind = "info") => {
    const id = next.current++;
    setItems((list) => [...list.slice(-2), { id, kind, text }]);
    if (kind === "error") haptics.error();
    window.setTimeout(() => setItems((list) => list.filter((item) => item.id !== id)), 3200);
  }, []);
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div className={s.toasts} aria-live="polite">
        {items.map((item) => {
          const Icon = item.kind === "success" ? CheckCircle2 : item.kind === "error" ? XCircle : Info;
          const tone = item.kind === "success" ? s.toastSuccess : item.kind === "error" ? s.toastError : s.toastInfo;
          return (
            <div key={item.id} className={`${s.toast} ${tone}`} role="status">
              <Icon size={20} aria-hidden />
              <span>{item.text}</span>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}

/* ---------- Confetti (gold, on a successful purchase) ---------- */
const CONFETTI_COLORS = ["#F7D794", "#E0A84E", "#FFE7A3", "#6D5BFF", "#FF7AA8"];
/** In the winter season some pieces are snow. */
const WINTER_CONFETTI = ["#F7D794", "#FFFFFF", "#BFE0FF", "#E0A84E", "#FF5D73"];

export function Confetti({ run }: { run: boolean }) {
  const pieces = useMemo(() => {
    const colors = winterOn() ? WINTER_CONFETTI : CONFETTI_COLORS;
    return Array.from({ length: 42 }, (_, i) => ({
      left: Math.random() * 100,
      delay: Math.random() * 0.35,
      dx: `${(Math.random() - 0.5) * 160}px`,
      rot: `${(Math.random() - 0.5) * 900}deg`,
      color: colors[i % colors.length],
    }));
  }, [run]);
  if (!run || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return null;
  return createPortal(
    <div className={s.confetti} aria-hidden>
      {pieces.map((p, i) => (
        <span
          key={i}
          className={s.piece}
          style={
            {
              left: `${p.left}%`,
              background: p.color,
              animationDelay: `${p.delay}s`,
              "--dx": p.dx,
              "--rot": p.rot,
            } as React.CSSProperties
          }
        />
      ))}
    </div>,
    document.body,
  );
}

/* ---------- Gate: opened outside Telegram ---------- */
export function OpenInTelegram() {
  const t = useT();
  return (
    <main className={s.gate}>
      <div className={s.wordmark}>PREMORA</div>
      <div className={s.tagline}>{t("app.tagline")}</div>
      <div className={s.illustrations}>
        <Illustration kind="stars" size={64} />
        <Illustration kind="premium" size={64} />
        <Illustration kind="gifts" size={64} />
      </div>
      <h2>{t("open.title")}</h2>
      <p className="muted">{t("open.text", { bot: BOT_USERNAME })}</p>
      <Button block onClick={() => (window.location.href = `https://t.me/${BOT_USERNAME}`)}>
        {t("open.button")}
      </Button>
    </main>
  );
}

export function BootSkeleton({ children }: { children: ReactNode }) {
  return <div className={s.boot}>{children}</div>;
}

/* ---------- Load failure with a retry ---------- */
export function ErrorCard({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const t = useT();
  return (
    <Message
      icon={<XCircle size={28} aria-hidden />}
      title={t("error.load_title")}
      text={errorMessage(t, error)}
      action={
        <Button variant="secondary" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      }
    />
  );
}

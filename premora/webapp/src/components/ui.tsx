/** Small building blocks: Button, Card, Tabs, Skeleton, Badge, Money, Illustration, Field, Row, Message. */

import { useEffect, useRef, useState, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode } from "react";

import giftSvg from "../assets/illustrations/gift.svg";
import premiumSvg from "../assets/illustrations/premium.svg";
import starsSvg from "../assets/illustrations/stars.svg";
import { groupDigits } from "../lib/format";
import { haptics } from "../lib/haptics";
import s from "./ui.module.css";

const cx = (...names: Array<string | false | null | undefined>) => names.filter(Boolean).join(" ");

/* ---------- Button ---------- */
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "normal" | "small";
  block?: boolean;
  loading?: boolean;
  icon?: ReactNode;
};

export function Button({
  variant = "primary",
  size = "normal",
  block,
  loading,
  icon,
  className,
  children,
  disabled,
  onClick,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cx(s.button, s[variant], size === "small" && s.small, block && s.block, className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      onClick={(e) => {
        haptics.tap();
        onClick?.(e);
      }}
      {...rest}
    >
      {loading ? <span className={s.spinner} aria-hidden /> : icon}
      {children}
    </button>
  );
}

/* ---------- Card ---------- */
type CardProps = {
  children: ReactNode;
  className?: string;
  onClick?: () => void;
  selected?: boolean;
  style?: React.CSSProperties;
  ariaLabel?: string;
};

export function Card({ children, className, onClick, selected, style, ariaLabel }: CardProps) {
  if (onClick) {
    return (
      <button
        type="button"
        className={cx(s.card, s.cardInteractive, selected && s.cardSelected, className)}
        style={style}
        aria-label={ariaLabel}
        aria-pressed={selected}
        onClick={() => {
          haptics.select();
          onClick();
        }}
      >
        {children}
      </button>
    );
  }
  return (
    <div className={cx(s.card, selected && s.cardSelected, className)} style={style}>
      {children}
    </div>
  );
}

/* ---------- Tabs ---------- */
export function Tabs<T extends string>({
  items,
  value,
  onChange,
  label,
}: {
  items: Array<{ value: T; label: ReactNode }>;
  value: T;
  onChange: (value: T) => void;
  label?: string;
}) {
  return (
    <div className={s.tabs} role="tablist" aria-label={label}>
      {items.map((item) => (
        <button
          key={item.value}
          type="button"
          role="tab"
          aria-selected={item.value === value}
          className={cx(s.tab, item.value === value && s.tabActive)}
          onClick={() => {
            if (item.value !== value) haptics.select();
            onChange(item.value);
          }}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}

/* ---------- Skeleton ---------- */
export function Skeleton({ width = "100%", height = 16, radius }: { width?: number | string; height?: number | string; radius?: number }) {
  return <span className={s.skeleton} style={{ width, height, borderRadius: radius }} aria-hidden />;
}

/* ---------- Badge ---------- */
export function Badge({
  tone = "muted",
  children,
}: {
  tone?: "gold" | "violet" | "green" | "amber" | "red" | "muted";
  children: ReactNode;
}) {
  const toneClass = {
    gold: s.badgeGold,
    violet: s.badgeViolet,
    green: s.badgeGreen,
    amber: s.badgeAmber,
    red: s.badgeRed,
    muted: s.badgeMuted,
  }[tone];
  return <span className={cx(s.badge, toneClass)}>{children}</span>;
}

/* ---------- Money (counts up/down when the value changes) ---------- */
function useCountUp(value: number, duration = 650): number {
  const [shown, setShown] = useState(value);
  const from = useRef(value);
  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const start = from.current;
    if (reduce || start === value) {
      from.current = value;
      setShown(value);
      return;
    }
    let frame = 0;
    const began = performance.now();
    const tick = (now: number) => {
      const p = Math.min(1, (now - began) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      setShown(Math.round(start + (value - start) * eased));
      if (p < 1) frame = requestAnimationFrame(tick);
      else from.current = value;
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      from.current = value;
    };
  }, [value, duration]);
  return shown;
}

export function Money({
  value,
  size,
  gold,
  animate,
  sign,
  className,
}: {
  value: number;
  size?: number;
  gold?: boolean;
  animate?: boolean;
  sign?: boolean;
  className?: string;
}) {
  const counted = useCountUp(value);
  const shown = animate ? counted : value;
  const prefix = sign && value > 0 ? "+" : "";
  return (
    <span className={cx(s.money, gold && s.moneyGold, className)} style={size ? { fontSize: size } : undefined}>
      {prefix}
      {groupDigits(shown)}
      <span className={s.currency}>so'm</span>
    </span>
  );
}

/* ---------- Illustration ---------- */
export type IllustrationKind = "stars" | "premium" | "gifts";
const ILLUSTRATIONS: Record<IllustrationKind, string> = { stars: starsSvg, premium: premiumSvg, gifts: giftSvg };

export function illustrationFor(slug: string): IllustrationKind {
  if (slug.includes("premium")) return "premium";
  if (slug.includes("gift")) return "gifts";
  return "stars";
}

export function Illustration({ kind, size = 72 }: { kind: IllustrationKind; size?: number }) {
  return <img className={s.illustration} src={ILLUSTRATIONS[kind]} width={size} height={size} alt="" />;
}

/** A product's own picture (Telegram gifts), falling back to the category illustration. */
export function ProductArt({ image, kind, size = 72 }: { image?: string | null; kind: IllustrationKind; size?: number }) {
  const [failed, setFailed] = useState(false);
  if (!image || failed) return <Illustration kind={kind} size={size} />;
  return (
    <img
      className={s.illustration}
      src={image}
      width={size}
      height={size}
      alt=""
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}

/* ---------- Field ---------- */
export function Field({
  label,
  trailing,
  inputRef,
  ...input
}: InputHTMLAttributes<HTMLInputElement> & {
  label?: string;
  trailing?: ReactNode;
  inputRef?: React.Ref<HTMLInputElement>;
}) {
  return (
    <label style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {label && <span className={s.label}>{label}</span>}
      <span className={s.field}>
        <input {...input} className={cx(s.fieldInput, input.className)} ref={inputRef} />
        {trailing}
      </span>
    </label>
  );
}

export function Label({ children }: { children: ReactNode }) {
  return <span className={s.label}>{children}</span>;
}

/* ---------- Row ---------- */
export function Row({ label, children, muted }: { label: ReactNode; children: ReactNode; muted?: boolean }) {
  return (
    <div className={s.row}>
      <span className={muted === false ? undefined : "muted"}>{label}</span>
      <span>{children}</span>
    </div>
  );
}

/* ---------- Message (empty / error / info) ---------- */
export function Message({
  icon,
  title,
  text,
  action,
}: {
  icon?: ReactNode;
  title?: ReactNode;
  text?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className={s.message}>
      {icon && <div className={s.messageIcon}>{icon}</div>}
      {title && <h2>{title}</h2>}
      {text && <p className="muted">{text}</p>}
      {action}
    </div>
  );
}

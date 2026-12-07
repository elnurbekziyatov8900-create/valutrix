/** Top-up helpers: copy-to-clipboard field, expiry countdown, receipt picker. */

import { Copy, ImageUp, Timer } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { haptics } from "../lib/haptics";
import { useT } from "../lib/i18n";
import s from "../styles/money.module.css";
import { useToast } from "./chrome";
import { Button } from "./ui";

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Older webviews: fall back to a hidden textarea.
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  }
}

/** Shows ``display``; copies ``value`` (digits only for card numbers and amounts). */
export function CopyField({ display, value, label }: { display: string; value: string; label?: string }) {
  const t = useT();
  const toast = useToast();
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = window.setTimeout(() => setCopied(false), 1600);
    return () => window.clearTimeout(timer);
  }, [copied]);
  return (
    <button
      type="button"
      className={s.copy}
      aria-label={`${label ?? display} — ${t("common.copy")}`}
      onClick={async () => {
        if (await copyText(value)) {
          haptics.success();
          setCopied(true);
          toast(t("common.copied"), "success");
        }
      }}
    >
      <span className={s.copyValue}>{display}</span>
      <span className={s.copyAction}>
        <Copy size={15} aria-hidden />
        {copied ? t("common.copied") : t("common.copy")}
      </span>
    </button>
  );
}

function remaining(until: string | null): number {
  if (!until) return 0;
  return Math.max(0, Math.floor((new Date(until).getTime() - Date.now()) / 1000));
}

/** mm:ss until ``until``; calls ``onExpire`` once when it reaches zero. */
export function Countdown({ until, onExpire }: { until: string | null; onExpire?: () => void }) {
  const t = useT();
  const [left, setLeft] = useState(() => remaining(until));
  const fired = useRef(false);
  useEffect(() => {
    setLeft(remaining(until));
    const timer = window.setInterval(() => setLeft(remaining(until)), 1000);
    return () => window.clearInterval(timer);
  }, [until]);
  useEffect(() => {
    if (left === 0 && until && !fired.current) {
      fired.current = true;
      onExpire?.();
    }
  }, [left, until, onExpire]);
  if (!until) return null;
  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");
  return (
    <span className={s.countdown} role="timer">
      <Timer size={15} aria-hidden />
      {left > 0 ? t("card.time_left", { time: `${mm}:${ss}` }) : t("card.expired")}
    </span>
  );
}

const MAX_RECEIPT_BYTES = 10 * 1024 * 1024;

export function ReceiptPicker({
  busy,
  onPick,
  variant,
}: {
  busy: boolean;
  onPick: (file: File) => void;
  variant?: "secondary";
}) {
  const t = useT();
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <input
        ref={input}
        type="file"
        accept="image/*"
        className="visually-hidden"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (!file) return;
          if (!file.type.startsWith("image/")) return toast(t("card.not_image"), "error");
          if (file.size > MAX_RECEIPT_BYTES) return toast(t("card.too_large"), "error");
          onPick(file);
        }}
      />
      <Button
        block
        variant={variant}
        loading={busy}
        icon={<ImageUp size={18} aria-hidden />}
        onClick={() => input.current?.click()}
      >
        {busy ? t("card.uploading") : t("card.upload")}
      </Button>
    </>
  );
}

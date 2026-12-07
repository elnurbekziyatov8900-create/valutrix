/** Winter / New Year decorations: live snowfall, the hero garland and the New Year countdown. */

import { useEffect, useRef, useState } from "react";

import { useT } from "../lib/i18n";
import { newYearMoment, type NewYearMoment } from "../lib/season";
import s from "./winter.module.css";

function prefersReducedMotion(): boolean {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
}

interface Flake {
  x: number;
  y: number;
  r: number;
  speed: number;
  sway: number;
  phase: number;
  alpha: number;
}

function makeFlake(width: number, height: number, anywhere: boolean): Flake {
  const r = 0.6 + Math.random() * Math.random() * 2.4;
  return {
    x: Math.random() * width,
    y: anywhere ? Math.random() * height : -6,
    r,
    speed: 14 + r * 16 + Math.random() * 10,
    sway: 6 + Math.random() * 16,
    phase: Math.random() * Math.PI * 2,
    alpha: 0.35 + Math.random() * 0.55,
  };
}

/** Slow, sparse snow behind the page. Pauses in the background; off when motion is reduced. */
export function Snowfall() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx || prefersReducedMotion()) return;

    let width = 0;
    let height = 0;
    let flakes: Flake[] = [];
    let frame = 0;
    let last = 0;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const count = Math.max(28, Math.min(80, Math.round((width * height) / 9000)));
      flakes = flakes.slice(0, count);
      while (flakes.length < count) flakes.push(makeFlake(width, height, true));
    };

    const draw = (time: number) => {
      const dt = Math.min((time - last) / 1000, 0.05);
      last = time;
      const light = document.documentElement.dataset.theme === "light";
      ctx.clearRect(0, 0, width, height);
      for (const f of flakes) {
        f.y += f.speed * dt;
        f.phase += dt * 0.8;
        if (f.y > height + 6) Object.assign(f, makeFlake(width, height, false));
        const x = f.x + Math.sin(f.phase) * f.sway;
        ctx.globalAlpha = light ? f.alpha * 0.55 : f.alpha;
        ctx.fillStyle = light ? "#7d9cc4" : "#ffffff";
        ctx.beginPath();
        ctx.arc(x, f.y, f.r, 0, Math.PI * 2);
        ctx.fill();
      }
      frame = requestAnimationFrame(draw);
    };

    const start = () => {
      cancelAnimationFrame(frame);
      last = performance.now();
      frame = requestAnimationFrame(draw);
    };
    const onVisibility = () => (document.hidden ? cancelAnimationFrame(frame) : start());

    resize();
    start();
    window.addEventListener("resize", resize);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", resize);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  return <canvas ref={ref} className={s.snow} aria-hidden />;
}

/* ---------- Garland ---------- */
const BULB_COLORS = ["#f7d794", "#ff5d73", "#8fd3ff", "#7be0b0"];

/** Two sagging spans of wire between the hero's top corners. */
const WIRE = "M0 6 Q90 44 180 10 Q270 44 360 6";

function wirePoint(t: number): [number, number] {
  // Each half of WIRE is a quadratic curve; t runs 0..1 over the whole wire.
  const half = t < 0.5 ? 0 : 1;
  const u = half === 0 ? t * 2 : t * 2 - 1;
  const [x0, y0, cx, cy, x1, y1] = half === 0 ? [0, 6, 90, 44, 180, 10] : [180, 10, 270, 44, 360, 6];
  const a = (1 - u) * (1 - u);
  const b = 2 * (1 - u) * u;
  const c = u * u;
  return [a * x0 + b * cx + c * x1, a * y0 + b * cy + c * y1];
}

const BULBS = Array.from({ length: 12 }, (_, i) => {
  const [x, y] = wirePoint((i + 0.5) / 12);
  return {
    x,
    y,
    color: BULB_COLORS[i % BULB_COLORS.length],
    delay: `${(i * 0.37) % 2.2}s`,
  };
});

export function Garland() {
  return (
    <div className={s.garland} aria-hidden>
      <svg viewBox="0 0 360 64" preserveAspectRatio="none">
        <path d={WIRE} fill="none" stroke="currentColor" strokeWidth="1.6" vectorEffect="non-scaling-stroke" />
      </svg>
      {BULBS.map((b, i) => (
        <span
          key={i}
          className={s.bulb}
          style={
            {
              left: `${(b.x / 360) * 100}%`,
              top: `${b.y}px`,
              "--glow": b.color,
              animationDelay: b.delay,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}

/* ---------- Countdown ---------- */
function useNewYearMoment(): NewYearMoment | null {
  const [moment, setMoment] = useState(() => newYearMoment());
  useEffect(() => {
    const id = window.setInterval(() => setMoment(newYearMoment()), 30_000);
    return () => window.clearInterval(id);
  }, []);
  return moment;
}

const pad = (n: number) => String(n).padStart(2, "0");

export function NewYearCountdown() {
  const t = useT();
  const moment = useNewYearMoment();
  if (!moment) return null;
  if (moment.kind === "celebrate") {
    return <strong className={s.celebrate}>{t("winter.celebrate", { year: moment.year })}</strong>;
  }
  const parts = [
    { value: String(moment.days), unit: t("winter.days") },
    { value: pad(moment.hours), unit: t("winter.hours") },
    { value: pad(moment.minutes), unit: t("winter.minutes") },
  ];
  return (
    <div
      className={s.countdown}
      role="timer"
      aria-label={`${t("winter.countdown")}: ${parts.map((p) => `${p.value} ${p.unit}`).join(", ")}`}
    >
      <span className={s.countdownLabel}>{t("winter.countdown")}</span>
      <span className={s.countdownParts} aria-hidden>
        {parts.map((p) => (
          <span key={p.unit} className={s.part}>
            <span className={`${s.partValue} num`}>{p.value}</span>
            <span className={s.partUnit}>{p.unit}</span>
          </span>
        ))}
      </span>
    </div>
  );
}

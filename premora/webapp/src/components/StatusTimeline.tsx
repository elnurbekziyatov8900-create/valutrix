/** Order progress: created → paid → delivering → delivered (or a red final step). */

import { Check, Clock, Package, Undo2, X } from "lucide-react";

import type { Order } from "../lib/api";
import { formatDate } from "../lib/format";
import { useLang, useT, type Translate } from "../lib/i18n";
import s from "./shop.module.css";

type StepState = "done" | "current" | "todo" | "failed";

interface Step {
  title: string;
  time: string | null;
  state: StepState;
}

function stepsFor(order: Order, t: Translate): Step[] {
  const paid = order.paid_at !== null || order.status === "processing" || order.status === "delivered";
  const delivered = order.status === "delivered";
  const steps: Step[] = [
    { title: t("order.created"), time: order.created_at, state: "done" },
    { title: t("order.paid"), time: order.paid_at, state: paid ? "done" : order.status === "pending" ? "current" : "todo" },
  ];
  if (order.status === "cancelled" || order.status === "refunded") {
    steps.push({ title: t(`status.${order.status}`), time: null, state: "failed" });
    return steps;
  }
  steps.push({
    title: t("order.delivering"),
    time: null,
    state: delivered ? "done" : order.status === "processing" ? "current" : "todo",
  });
  steps.push({ title: t("order.delivered"), time: order.delivered_at, state: delivered ? "done" : "todo" });
  return steps;
}

const ICONS = { done: Check, current: Clock, todo: Package, failed: X } as const;

export function StatusTimeline({ order }: { order: Order }) {
  const t = useT();
  const lang = useLang();
  return (
    <ol className={s.timeline}>
      {stepsFor(order, t).map((step) => {
        const Icon = step.state === "failed" && order.status === "refunded" ? Undo2 : ICONS[step.state];
        const cls = {
          done: s.stepDone,
          current: s.stepCurrent,
          todo: "",
          failed: s.stepFailed,
        }[step.state];
        return (
          <li key={step.title} className={`${s.step} ${cls}`} aria-current={step.state === "current" ? "step" : undefined}>
            <span className={s.dot}>
              <Icon size={15} strokeWidth={2.6} aria-hidden />
            </span>
            <span className={s.stepText}>
              <span className={s.stepTitle}>{step.title}</span>
              {step.time && <span className={s.stepTime}>{formatDate(step.time, lang)}</span>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

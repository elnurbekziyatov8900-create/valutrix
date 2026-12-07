import { tg } from "./telegram";

export const haptics = {
  tap(): void {
    tg()?.HapticFeedback?.impactOccurred("light");
  },
  select(): void {
    tg()?.HapticFeedback?.selectionChanged();
  },
  success(): void {
    tg()?.HapticFeedback?.notificationOccurred("success");
  },
  error(): void {
    tg()?.HapticFeedback?.notificationOccurred("error");
  },
  warning(): void {
    tg()?.HapticFeedback?.notificationOccurred("warning");
  },
};

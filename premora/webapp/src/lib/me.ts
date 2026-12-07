/** The signed-in customer (``/me``), shared by every screen; refreshed after payments. */

import { createContext, useContext } from "react";

import type { Me } from "./api";

export interface MeValue {
  me: Me;
  refresh: () => Promise<Me | undefined>;
  update: (me: Me) => void;
}

export const MeContext = createContext<MeValue | null>(null);

export function useMe(): MeValue {
  const value = useContext(MeContext);
  if (!value) throw new Error("useMe outside MeContext");
  return value;
}

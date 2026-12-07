/** Catalog lookups shared by Home, Catalog and Checkout. */

import type { Catalog, Category, Product, Variant } from "./api";
import type { Translate } from "./i18n";
import { groupDigits } from "./format";

export interface VariantRef {
  category: Category;
  product: Product;
  variant: Variant;
}

export function allVariants(catalog: Catalog): VariantRef[] {
  return catalog.categories.flatMap((category) =>
    category.products.flatMap((product) => product.variants.map((variant) => ({ category, product, variant }))),
  );
}

export function findVariant(catalog: Catalog, id: number): VariantRef | undefined {
  return allVariants(catalog).find((ref) => ref.variant.id === id);
}

/** Big headline for a variant card: "100" (Stars), "3 oy" (Premium), or the variant name. */
export function variantHeadline(ref: VariantRef, t: Translate): { big: string; small: string } {
  const slug = ref.category.slug;
  if (slug === "stars") return { big: groupDigits(ref.variant.quantity), small: "Stars" };
  if (slug === "premium") return { big: t("catalog.months", { n: ref.variant.quantity }), small: "Premium" };
  return { big: ref.variant.name, small: ref.product.name };
}

/** One-line label for confirmations: "100 Stars", "Telegram Premium · 3 oy". */
export function variantLabel(ref: VariantRef, t: Translate): string {
  const { big, small } = variantHeadline(ref, t);
  return ref.category.slug === "stars" ? `${big} ${small}` : `${small} · ${big}`;
}

const CATEGORY_TITLES: Record<string, "cat.stars" | "cat.premium" | "cat.gifts"> = {
  stars: "cat.stars",
  premium: "cat.premium",
  gifts: "cat.gifts",
};
const CATEGORY_HINTS: Record<string, "cat.stars_hint" | "cat.premium_hint" | "cat.gifts_hint"> = {
  stars: "cat.stars_hint",
  premium: "cat.premium_hint",
  gifts: "cat.gifts_hint",
};

export function categoryTitle(category: Category, t: Translate): string {
  const key = CATEGORY_TITLES[category.slug];
  return key ? t(key) : category.name;
}

export function categoryHint(category: Category, t: Translate): string | null {
  const key = CATEGORY_HINTS[category.slug];
  return key ? t(key) : null;
}

export function cheapest(category: Category): number | null {
  const prices = category.products.flatMap((p) => p.variants.map((v) => v.price));
  return prices.length ? Math.min(...prices) : null;
}

/** Top-up amount that covers a shortfall, rounded up to a whole thousand. */
export function topupFor(need: number, min: number): number {
  return Math.max(min, Math.ceil(need / 1000) * 1000);
}

/** Order title in the customer's language: "100 Stars", "Premium · 3 oy", else the stored variant name. */
export function orderTitle(order: { product: string; variant: string; quantity: number }, t: Translate): string {
  const product = order.product.toLowerCase();
  if (product.includes("premium")) return `Premium · ${t("catalog.months", { n: order.quantity })}`;
  if (product.includes("stars")) return `${groupDigits(order.quantity)} Stars`;
  return order.variant;
}

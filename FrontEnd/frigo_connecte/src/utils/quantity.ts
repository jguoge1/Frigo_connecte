/** Quantities read from a receipt: "x2" for units, "0,532 kg" for weights and volumes. */

export const formatNumber = (n: number): string =>
  String(Math.round(n * 1000) / 1000).replace('.', ',');

const isMeasured = (unit?: string | null): boolean => unit === 'kg' || unit === 'l';

/** Short text shown next to an article in the review list. */
export const describeQuantity = (quantity: number, unit?: string | null): string =>
  isMeasured(unit) ? `${formatNumber(quantity)} ${unit}` : `×${formatNumber(quantity)}`;

/** Name stored in the fridge, in the same "(x2)" style as manually added products. */
export const labelWithQuantity = (
  name: string,
  quantity?: number | null,
  unit?: string | null
): string => {
  if (!quantity || quantity <= 0) return name;
  if (isMeasured(unit)) return `${name} (${formatNumber(quantity)} ${unit})`;
  return quantity > 1 ? `${name} (x${formatNumber(quantity)})` : name;
};

/** Only whole numbers of units can be changed with the +/- buttons. */
export const canAdjustQuantity = (unit?: string | null): boolean => !isMeasured(unit);

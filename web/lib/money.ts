/** Integer TSh only: `formatTsh(1234567)` → `TSh 1,234,567`. */
export function formatTsh(n: number): string {
  if (!Number.isInteger(n)) {
    throw new Error(`Money must be a whole number of TSh, got ${n}`);
  }
  const sign = n < 0 ? "-" : "";
  return `${sign}TSh ${Math.abs(n).toLocaleString("en-US")}`;
}

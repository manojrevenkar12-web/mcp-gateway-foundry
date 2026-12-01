export const fmt = {
  int: (v: number) => v.toLocaleString("en-GB", { maximumFractionDigits: 0 }),
  one: (v: number) => v.toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 }),
  two: (v: number) => v.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
  pct: (v: number) => `${(v * 100).toFixed(1)}%`,
  gbp: (v: number) => `£${v.toLocaleString("en-GB", { maximumFractionDigits: 0 })}`,
  gbp2: (v: number) => `£${v.toFixed(2)}`,
};

export function signed(v: number, f: (x: number) => string): string {
  if (Math.abs(v) < 5e-4 || f(Math.abs(v)) === f(0)) return f(0);
  return (v > 0 ? "+" : "−") + f(Math.abs(v));
}

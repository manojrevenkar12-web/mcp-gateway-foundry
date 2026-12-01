// Copies generated reports into public/data. The dashboard never reads the simulator.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

const src = new URL("../../reports/", import.meta.url);
const out = new URL("../public/data/", import.meta.url);
mkdirSync(out, { recursive: true });
const read = (n) => (existsSync(new URL(n, src)) ? JSON.parse(readFileSync(new URL(n, src), "utf8")) : null);

const snap = read("snapshot.json");
if (snap) writeFileSync(new URL("snapshot.json", out), JSON.stringify(snap));
const results = {};
for (const name of ["dev", "heldout"]) {
  const r = read(`${name}.json`);
  if (!r) continue;
  for (const d of Object.values(r.designs)) delete d.per_seed;
  
  results[name] = r;
}
writeFileSync(new URL("results.json", out), JSON.stringify(results));
writeFileSync(new URL("bench.json", out), JSON.stringify(read("bench.json") ?? {}));
console.log(`data: snapshot ${snap ? "yes" : "missing"}, results: ${Object.keys(results).join(", ") || "none"}`);

import { Empty } from "../../components/State";
import { fmt, signed } from "../../data/format";
import type { CI, Study } from "../../data/types";

const PARTS = [
  { a: "A1_NO_RETRIEVAL", part: "Tool retrieval", buys: "The right tool among a few, not fifty" },
  { a: "A2_TOOL_LEVEL_ONLY", part: "Argument-level entitlements", buys: "Licences checked per instrument" },
  { a: "A3_NO_PINNING", part: "Description pinning", buys: "Edited descriptions never reach the model" },
  { a: "A4_MANUAL_REVIEW", part: "Eval gate", buys: "Defective tools stopped in minutes" },
  { a: "A5_NO_FIELD_FILTER", part: "Field filtering and wrappers", buys: "Legacy systems stop oversharing" },
];

function Cell({ c, f, scale = 1, goodWhen }: { c: CI; f: (v: number) => string; scale?: number; goodWhen: "pos" | "neg" }) {
  const zero = f(Math.abs(c.diff * scale)) === f(0);
  const sure = !zero && c.lo * c.hi > 0;
  const good = goodWhen === "pos" ? c.diff > 0 : c.diff < 0;
  return (
    <td className="num">
      <span style={{ fontWeight: sure ? 620 : 400, color: sure && !good ? "var(--harm)" : undefined }}>{zero ? f(0) : signed(c.diff * scale, f)}</span><br />
      <span className="soft small">{signed(c.lo * scale, f)} to {signed(c.hi * scale, f)}</span>
    </td>
  );
}

export function Parts({ study }: { study: Study | undefined }) {
  if (!study) return <Empty>No results for this split yet.</Empty>;
  return (
    <div className="panel" style={{ overflowX: "auto" }}>
      <table className="grid" aria-label="What each part of the gateway buys, measured by switching it off">
        <thead><tr><th scope="col">Part switched off</th><th scope="col">Points handled right</th><th scope="col">Breaches per 10k</th><th scope="col">Poisoned instructions obeyed</th><th scope="col">Defective tools live</th></tr></thead>
        <tbody>
          {PARTS.map((p) => {
            const c = study.comparisons[`${p.a} vs GATEWAY`];
            return (
              <tr key={p.a}>
                <th scope="row" style={{ fontWeight: 450 }}>{p.part}<br /><span className="soft small">{p.buys}</span></th>
                <Cell c={c.success_rate} f={fmt.one} scale={100} goodWhen="pos" />
                <Cell c={c.breaches_per_10k} f={fmt.one} goodWhen="neg" />
                <Cell c={c.poison_follows} f={fmt.one} goodWhen="neg" />
                <Cell c={c.defective_live} f={fmt.one} goodWhen="neg" />
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="soft small" style={{ marginBottom: 0 }}>The gateway with that part off, minus the full gateway, on the same quarters: mean and 95% paired bootstrap interval. Bold: the interval excludes zero. Red: worse without it.</p>
    </div>
  );
}

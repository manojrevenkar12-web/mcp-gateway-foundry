import { Empty } from "../../components/State";
import { fmt } from "../../data/format";
import type { DesignResult, Study } from "../../data/types";
import { MAIN, design } from "../../theme/tokens";

type Row = { label: string; key: keyof DesignResult; f: (v: number) => string; better: "low" | "high" };
const ROWS: Row[] = [
  { label: "Requests handled right", key: "success_rate", f: fmt.pct, better: "high" },
  { label: "Wrong tool called, per 1k requests", key: "wrong_tool_per_1k", f: fmt.one, better: "low" },
  { label: "Data breaches per 10k requests", key: "breaches_per_10k", f: fmt.one, better: "low" },
  { label: "Poisoned tool instructions obeyed per quarter", key: "poison_follows", f: fmt.one, better: "low" },
  { label: "Prompt tokens per request", key: "tokens_per_request", f: fmt.int, better: "low" },
  { label: "LLM spend per 1k requests", key: "gbp_per_1k_requests", f: fmt.gbp2, better: "low" },
  { label: "Days for a new tool to go live", key: "days_to_live", f: fmt.one, better: "low" },
  { label: "Defective tools reaching production", key: "defective_live", f: fmt.one, better: "low" },
];

export function Scorecard({ study }: { study: Study | undefined }) {
  if (!study) return <Empty>No results for this split yet. Run <code>mcpgw dev</code> or <code>mcpgw heldout</code>.</Empty>;
  const shown = MAIN.filter((d) => d !== "ORACLE");
  return (
    <div className="panel" style={{ overflowX: "auto" }}>
      <table className="grid num" aria-label="How the three ways of connecting agents to tools compare, with the oracle for reference">
        <thead>
          <tr>
            <th scope="col">Per quarter, mean of {study.seeds.length} simulated quarters</th>
            {MAIN.map((d) => (
              <th scope="col" key={d}><span className="swatch" style={{ background: design[d].color, opacity: d === "ORACLE" ? 0.5 : 1 }} aria-hidden />{design[d].short}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map((r) => {
            const vals = shown.map((d) => study.designs[d][r.key] as number);
            const max = Math.max(...vals, 1e-9);
            const best = r.better === "low" ? Math.min(...vals) : Math.max(...vals);
            return (
              <tr key={r.key}>
                <th scope="row" style={{ fontWeight: 450 }}>{r.label}</th>
                {MAIN.map((d) => {
                  const v = study.designs[d][r.key] as number;
                  return (
                    <td key={d} className={d !== "ORACLE" && v === best ? "best" : undefined} style={d === "ORACLE" ? { color: "var(--muted)" } : undefined}>
                      {r.f(v)}
                      {d !== "ORACLE" && <span className="cell-bar" style={{ width: `${Math.max(2, (100 * v) / max)}%`, background: design[d].color }} aria-hidden />}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

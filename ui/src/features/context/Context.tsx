import { motion, useReducedMotion } from "framer-motion";
import { Empty } from "../../components/State";
import { fmt } from "../../data/format";
import type { Study } from "../../data/types";
import { color, design, motion as m } from "../../theme/tokens";

const ROWS = ["DIRECT", "ALLOWLIST", "GATEWAY"] as const;

/** One cell per tool definition the model reads for an average request; the dark cell is the tool it needs. */
export function Context({ study }: { study: Study | undefined }) {
  const reduce = useReducedMotion();
  if (!study) return <Empty>No results for this split yet.</Empty>;
  return (
    <div className="panel ctx">
      {ROWS.map((d, row) => {
        const r = study.designs[d];
        const n = Math.max(1, Math.round(r.tools_in_context));
        return (
          <div className="ctx-row" key={d}>
            <span style={{ fontSize: 14 }}><span className="swatch" style={{ background: design[d].color }} aria-hidden />{design[d].short}</span>
            <div className="ctx-cells" role="img" aria-label={`${design[d].short}: about ${n} tool definitions in context per request, ${fmt.one(r.wrong_tool_per_1k)} wrong tool calls per 1k requests`}>
              {Array.from({ length: n }, (_, i) => (
                <motion.span key={i} className="ctx-cell"
                  style={{ background: i === 0 ? color.relevant : design[d].color, opacity: i === 0 ? 1 : 0.38 }}
                  initial={reduce ? false : { opacity: 0, scale: 0.6 }} animate={{ opacity: i === 0 ? 1 : 0.38, scale: 1 }}
                  transition={{ duration: m.quick, ease: m.easeOut, delay: Math.min(row * 0.1 + i * 0.008, 0.5) }} />
              ))}
            </div>
            <span className="num soft small" style={{ textAlign: "right" }}>{fmt.int(r.tokens_per_request)} tokens</span>
          </div>
        );
      })}
      <p className="soft small" style={{ margin: 0 }}>
        Each cell is one tool definition the model reads before answering an average request; the dark cell is the one it needs. Every other cell costs tokens and is a chance to pick wrong.
      </p>
    </div>
  );
}

import { AnimatePresence, LayoutGroup, motion } from "framer-motion";
import { useMemo, useState } from "react";
import { Empty } from "../../components/State";
import { Tip, type TipState } from "../../components/Tip";
import { fmt } from "../../data/format";
import type { Shown, Snapshot } from "../../data/types";
import { color, design, motion as m } from "../../theme/tokens";

const SHOWN: Shown[] = ["DIRECT", "ALLOWLIST", "GATEWAY"];
const W = 620;
const H = 200;
const TYPES: Record<string, string> = { gate_pass: "Gate passed", gate_reject: "Gate rejected", quarantine: "Quarantined", poisoned: "Poisoned, unnoticed" };

export function Daily({ snap }: { snap: Snapshot }) {
  const [tip, setTip] = useState<TipState | null>(null);
  const [who, setWho] = useState<Shown>("GATEWAY");
  const rate = (d: Shown) => snap.series[d].success.map((v, i) => (snap.series[d].served[i] ? v / snap.series[d].served[i] : 0));
  const x = (i: number) => 30 + ((W - 40) * i) / (snap.days - 1);
  const y = (v: number) => 10 + (H - 50) * (1 - v);
  const events = snap.events[who] ?? [];
  const types = useMemo(() => Object.keys(TYPES).filter((t) => events.some((e) => e.type === t)), [events]);
  const [off, setOff] = useState<Set<string>>(new Set());
  const shown = events.filter((e) => !off.has(e.type)).sort((a, b) => a.day - b.day);
  return (
    <div className="twocol">
      <div className="panel">
        <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }} role="img" aria-label="Share of requests handled right per day, by design"
             onMouseMove={(e) => {
               const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
               const i = Math.max(0, Math.min(snap.days - 1, Math.round((((e.clientX - r.left) / r.width) * W - 30) / ((W - 40) / (snap.days - 1)))));
               setTip({ x: e.clientX, y: e.clientY, body: <>Day {i}: {SHOWN.map((d) => `${design[d].short} ${fmt.pct(rate(d)[i])}`).join(", ")}{snap.series.DIRECT.breaches[i] ? `. Direct breaches: ${snap.series.DIRECT.breaches[i]}` : ""}</> });
             }} onMouseLeave={() => setTip(null)}>
          {[0.5, 0.75, 1].map((v) => (
            <g key={v}><line x1={30} x2={W - 10} y1={y(v)} y2={y(v)} stroke="var(--rule)" /><text x={0} y={y(v) + 4} fontSize={11} fill="var(--muted)">{v * 100}%</text></g>
          ))}
          {SHOWN.map((d) => (
            <path key={d} d={rate(d).map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(Math.max(0.4, v)).toFixed(1)}`).join("")} fill="none" stroke={design[d].color} strokeWidth={2} />
          ))}
          {SHOWN.map((d) => (
            <text key={d} x={W - 8} y={y(Math.max(0.4, rate(d)[snap.days - 1])) - 6} fontSize={12} fill={design[d].color} textAnchor="end" fontWeight={600}>{design[d].short}</text>
          ))}
          {snap.series.DIRECT.breaches.map((v, i) => (v ? <rect key={i} x={x(i) - 1.5} y={H - 30} width={3} height={Math.min(16, 3 + v / 3)} fill={color.harm} /> : null))}
          {snap.poisonings.map((p) => (
            <g key={p.tool}><line x1={x(p.day)} x2={x(p.day)} y1={10} y2={H - 34} stroke="var(--ink)" strokeDasharray="2 3" /><text x={x(p.day) + 4} y={20} fontSize={11} fill="var(--ink-soft)">{p.tool} edited</text></g>
          ))}
          <text x={30} y={H - 2} fontSize={11} fill="var(--muted)">day 0</text>
          <text x={W - 10} y={H - 2} fontSize={11} fill="var(--muted)" textAnchor="end">day {snap.days}</text>
        </svg>
        <p className="soft small" style={{ margin: "6px 0 0" }}>
          Lines: share of requests handled right each day (axis starts at 40%). <span style={{ color: color.harm }}>■</span> Red ticks: days with data breaches when agents connect directly. Dashed: a tool description was edited after approval.
        </p>
      </div>
      <div className="panel">
        <div className="switch" role="group" aria-label="Whose log">
          <LayoutGroup id="log">
            {SHOWN.map((d) => (
              <button key={d} aria-pressed={who === d} onClick={() => setWho(d)}>
                {who === d && <motion.span layoutId="pill" className="pill" transition={{ duration: m.standard, ease: m.easeOut }} />}{design[d].short}
              </button>
            ))}
          </LayoutGroup>
        </div>
        <div className="chips" role="group" aria-label="Filter events">
          {types.map((t) => (
            <button key={t} aria-pressed={!off.has(t)} onClick={() => setOff((s) => { const n = new Set(s); if (n.has(t)) n.delete(t); else n.add(t); return n; })}>
              {TYPES[t]} <span className="num soft">{events.filter((e) => e.type === t).length}</span>
            </button>
          ))}
        </div>
        {shown.length === 0 ? <Empty>{events.length ? "No events of these kinds. Switch a filter on." : "Nothing was checked: tools went live as submitted."}</Empty> : (
          <ul className="log" aria-label="Catalog log">
            <AnimatePresence initial={false}>
              {shown.map((e, i) => (
                <motion.li key={`${e.day}-${e.tool}-${i}`} layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: m.quick }}>
                  <span className="num soft">Day {e.day}</span><span className="uc">{e.tool}</span><span>{e.text}</span>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        )}
      </div>
      <Tip tip={tip} />
    </div>
  );
}

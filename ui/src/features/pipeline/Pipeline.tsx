import { Empty } from "../../components/State";
import type { Shown, Snapshot } from "../../data/types";
import { design } from "../../theme/tokens";

const COLS: Shown[] = ["DIRECT", "ALLOWLIST", "GATEWAY"];
const DEFECT: Record<string, string> = { vague: "vague description", broken: "fails calls", slow: "slow", undeclared: "undeclared licensed fields", collides: "duplicates a live tool" };

export function Pipeline({ snap }: { snap: Snapshot }) {
  if (!snap.contributions.length) return <Empty>No tools were contributed this quarter.</Empty>;
  const cell = (c: Snapshot["contributions"][number], d: Shown) => {
    const t = c.ttl[d];
    if (t === null || t === undefined) return <span className="soft">withdrawn</span>;
    const shippedDefective = c.defects.length > 0 && d === "DIRECT";
    return <span className={shippedDefective ? "no" : undefined}>{t === 0 ? "same day" : `${t} d`}{shippedDefective ? ", with defects" : ""}</span>;
  };
  return (
    <div className="panel pipe" style={{ overflowX: "auto" }}>
      <table className="grid" aria-label="Tools contributed this quarter and how long each took to go live">
        <thead>
          <tr>
            <th scope="col">Contributed tool</th><th scope="col">Day</th><th scope="col" style={{ textAlign: "left" }}>Known defects</th>
            {COLS.map((d) => <th scope="col" key={d}><span className="swatch" style={{ background: design[d].color }} aria-hidden />{design[d].short}</th>)}
          </tr>
        </thead>
        <tbody>
          {snap.contributions.map((c) => (
            <tr key={c.tool}>
              <th scope="row" style={{ fontWeight: 450 }}>{c.tool}<br /><span className="soft small">{c.new ? "new job nobody could do before" : "copy of an existing tool"}</span></th>
              <td className="num">{c.day}</td>
              <td style={{ textAlign: "left" }}>{c.defects.length ? c.defects.map((d) => <span className="tag" key={d}>{DEFECT[d] ?? d}</span>) : <span className="soft">none</span>}</td>
              {COLS.map((d) => <td key={d} className="num">{cell(c, d)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="soft small" style={{ marginBottom: 0 }}>
        Days from submission to live. Direct connection ships everything the same day, defects included. The gateway's checks reject defective tools in minutes; the team fixes and resubmits. Copies of existing tools are withdrawn in favour of the owner's tool.
      </p>
    </div>
  );
}

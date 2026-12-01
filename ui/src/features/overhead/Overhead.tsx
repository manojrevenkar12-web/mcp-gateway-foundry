import { fmt } from "../../data/format";
import type { Bench, Snapshot } from "../../data/types";

export function Overhead({ snap, bench }: { snap: Snapshot; bench: Bench }) {
  const e = snap.estate;
  return (
    <div className="panel">
      <div className="facts">
        <div><strong className="num">{e.tools}</strong><span className="soft small">tools from {e.servers} teams' MCP servers at the start of the quarter</span></div>
        <div><strong className="num">{e.duplicated_jobs} of {e.jobs}</strong><span className="soft small">jobs served by more than one team's tool</span></div>
        <div><strong className="num">{e.legacy}</strong><span className="soft small">tools on legacy backends that check nothing</span></div>
        {bench.find_ms_p99 !== undefined && <div><strong className="num">{fmt.two(bench.find_ms_p99)} ms</strong><span className="soft small">find_tools at p99 over {bench.catalog_size} tools, measured</span></div>}
        {bench.call_ms_p50 !== undefined && <div><strong className="num">{fmt.one(bench.call_ms_p50!)} ms</strong><span className="soft small">a tool call through the gateway over MCP at p50, {fmt.int(bench.calls_per_s!)} calls a second in one process</span></div>}
      </div>
    </div>
  );
}

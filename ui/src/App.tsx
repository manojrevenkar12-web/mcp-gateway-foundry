import { LayoutGroup, motion } from "framer-motion";
import { useState } from "react";
import { Failed, Loading } from "./components/State";
import type { Bench, Results, Snapshot } from "./data/types";
import { useJson } from "./data/useJson";
import { Context } from "./features/context/Context";
import { Daily } from "./features/daily/Daily";
import { Overhead } from "./features/overhead/Overhead";
import { Parts } from "./features/parts/Parts";
import { Pipeline } from "./features/pipeline/Pipeline";
import { Scorecard } from "./features/scorecard/Scorecard";
import { motion as m } from "./theme/tokens";

type Split = "heldout" | "dev";

export function App() {
  const snap = useJson<Snapshot>("data/snapshot.json");
  const results = useJson<Results>("data/results.json");
  const bench = useJson<Bench>("data/bench.json");
  const [split, setSplit] = useState<Split>("heldout");
  if (snap.state === "loading" || results.state === "loading") return <main className="page"><Loading what="the quarter review" /></main>;
  if (snap.state === "error") return <main className="page"><Failed message={snap.message} hint="Run mcpgw snapshot, then npm run data, to generate the dashboard's data." /></main>;
  const res: Results = results.state === "ready" ? results.data : {};
  const available = (["heldout", "dev"] as Split[]).filter((s) => res[s]);
  const active: Split = res[split] ? split : available[0] ?? "heldout";
  const study = res[active];
  const s = snap.data;
  return (
    <main className="page">
      <header className="top">
        <div>
          <h1>One MCP front door, quarter review</h1>
          <p className="soft">400 people's agents reaching {s.estate.tools} tools from {s.estate.servers} teams, three ways: straight to every server, through an allowlist proxy, and through the gateway. Same requests, same tools, same luck.</p>
        </div>
        {available.length > 1 && (
          <div className="switch" role="group" aria-label="Which quarters">
            <LayoutGroup id="split">
              {available.map((k) => (
                <button key={k} aria-pressed={active === k} onClick={() => setSplit(k)}>
                  {active === k && <motion.span layoutId="split-pill" className="pill" transition={{ duration: m.standard, ease: m.easeOut }} />}
                  {k === "heldout" ? "Held-out quarters" : "Dev quarters"}
                </button>
              ))}
            </LayoutGroup>
          </div>
        )}
      </header>
      {results.state === "error" && <Failed message={results.message} hint="Run mcpgw dev to generate results." />}

      <section className="block" aria-labelledby="h-ctx">
        <h2 id="h-ctx">What the model reads before it answers</h2>
        <p className="lede">Fewer, better tool definitions: fewer wrong calls and a fraction of the tokens.</p>
        <Context study={study} />
      </section>

      <section className="block" aria-labelledby="h-score">
        <h2 id="h-score">Right answers, no leaks</h2>
        <p className="lede">{active === "heldout" ? "Held-out quarters ran once, with request wording the gateway was never tuned on, and are locked." : "Dev quarters were used for tuning; read the held-out quarters for the honest numbers."}</p>
        <Scorecard study={study} />
      </section>

      <section className="block" aria-labelledby="h-daily">
        <h2 id="h-daily">The quarter, day by day</h2>
        <p className="lede">One dev quarter. Watch what happens the day an approved tool's description is edited to carry instructions for the model.</p>
        <Daily snap={s} />
      </section>

      <section className="block" aria-labelledby="h-pipe">
        <h2 id="h-pipe">Contributions, from submission to live</h2>
        <p className="lede">Teams add tools all quarter. Some are vague, flaky, or copies of a tool that already works.</p>
        <Pipeline snap={s} />
      </section>

      <section className="block" aria-labelledby="h-parts">
        <h2 id="h-parts">What each part buys</h2>
        <p className="lede">Each part switched off in turn. No single part carries the load.</p>
        <Parts study={study} />
      </section>

      <section className="block" aria-labelledby="h-estate">
        <h2 id="h-estate">The estate and the overhead</h2>
        <Overhead snap={s} bench={bench.state === "ready" ? bench.data : {}} />
      </section>

      <footer className="foot">Everything here comes from generated reports in <code>reports/</code>. The enterprise, its people and its models are simulated; the gateway is real code.</footer>
    </main>
  );
}

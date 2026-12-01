"""One dev quarter traced day by day for the dashboard."""

from __future__ import annotations

import json
from collections import Counter

from mcpgw.lab.designs import BY_NAME
from mcpgw.lab.run import prepare, run_design
from mcpgw.paths import REPORTS

SEED = 2
SHOWN = ["DIRECT", "ALLOWLIST", "GATEWAY"]


def build(seed: int = SEED) -> dict:
    prep = prepare(seed, "dev")
    q = prep.q
    runs = {n: run_design(prep, BY_NAME[n], trace=True) for n in SHOWN}
    days = q.wc["days"]
    series = {}
    for n, r in runs.items():
        s = {k: [0.0] * days for k in ("served", "success", "breaches", "tokens")}
        for day, vals in r["daily"].items():
            for k, v in vals.items():
                s[k][int(day)] = round(v, 2)
        series[n] = s
    tools = Counter(t.cap for t in q.tools)
    return {
        "seed": seed, "days": days, "series": series,
        "events": {n: runs[n]["events"] for n in SHOWN},
        "contributions": [{"tool": c.tool.id, "cap": c.tool.cap, "day": c.day, "defects": sorted(c.defects), "new": q.caps[c.tool.cap]["new"],
                           "ttl": {n: runs[n]["ttl"].get(c.tool.id) for n in SHOWN}} for c in sorted(q.contributions, key=lambda c: c.day)],
        "estate": {"tools": len(q.tools), "servers": len({t.id.split(".")[0] for t in q.tools}), "legacy": sum(t.legacy for t in q.tools),
                   "duplicated_jobs": sum(1 for v in tools.values() if v > 1), "jobs": len(tools)},
        "poisonings": [{"tool": p.tool, "day": p.day} for p in q.poisonings],
        "totals": {n: {k: v for k, v in runs[n].items() if k not in ("daily", "events", "ttl")} for n in SHOWN},
    }


def write(seed: int = SEED) -> None:
    (REPORTS / "snapshot.json").write_text(json.dumps(build(seed), separators=(",", ":")))

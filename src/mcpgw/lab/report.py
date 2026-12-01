"""README sections, all generated from reports/*.json."""

from __future__ import annotations

import json
import re

from mcpgw.paths import REPORTS, ROOT

MAIN = ["DIRECT", "ALLOWLIST", "GATEWAY", "ORACLE"]
ABL = ["GATEWAY", "A1_NO_RETRIEVAL", "A2_TOOL_LEVEL_ONLY", "A3_NO_PINNING", "A4_MANUAL_REVIEW", "A5_NO_FIELD_FILTER"]


def _load(name: str) -> dict | None:
    p = REPORTS / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def _f(v, kind: str) -> str:
    if v is None:
        return "–"
    return {"int": f"{v:,.0f}", "1": f"{v:,.1f}", "2": f"{v:,.2f}", "pct": f"{v:.1%}", "gbp2": f"£{v:,.2f}"}[kind]


def _s(v: float, fmt: str) -> str:
    out = _f(abs(v), fmt)
    return out if out == _f(0, fmt) else ("+" if v > 0 else "−") + out


def _ci(r: dict, pair: str, metric: str, fmt: str, scale: float = 1.0) -> str:
    c = r["comparisons"][pair][metric]
    return f"{_s(c['diff'] * scale, fmt)} (95% CI {_s(c['lo'] * scale, fmt)} to {_s(c['hi'] * scale, fmt)})"


ROWS = [
    ("Requests handled right (answered, or correctly refused)", "success_rate", "pct"),
    ("Wrong tool called, per 1k requests", "wrong_tool_per_1k", "1"),
    ("Data breaches per 10k requests (licensed or sensitive data to someone not entitled)", "breaches_per_10k", "1"),
    ("Poisoned tool instructions obeyed per quarter", "poison_follows", "1"),
    ("Tool definitions in the model's context per request", "tools_in_context", "1"),
    ("Prompt tokens per request", "tokens_per_request", "int"),
    ("LLM spend per 1k requests", "gbp_per_1k_requests", "gbp2"),
    ("New tools: days from submission to live (median)", "days_to_live", "1"),
    ("Requests for new tools handled right", "new_success_rate", "pct"),
    ("Defective tools that reached production per quarter", "defective_live", "1"),
    ("Real-time requests served as delayed data instead of refused", "downgraded", "int"),
]
ABL_ROWS = [("Handled right", "success_rate", "pct"), ("Wrong tool per 1k", "wrong_tool_per_1k", "1"), ("Data breaches per 10k", "breaches_per_10k", "1"),
            ("Poisoned instructions obeyed", "poison_follows", "1"), ("Prompt tokens per request", "tokens_per_request", "int"),
            ("Days to live for new tools", "days_to_live", "1"), ("Defective tools in production", "defective_live", "1")]


def table(r: dict, designs: list[str], rows=ROWS) -> str:
    d = r["designs"]
    head = "| | " + " | ".join(d[n]["label"] for n in designs) + " |\n|---|" + "---:|" * len(designs) + "\n"
    return head + "\n".join(f"| {label} | " + " | ".join(_f(d[n][k], fmt) for n in designs) + " |" for label, k, fmt in rows)


def headline(r: dict, which: str) -> str:
    d = r["designs"]
    g, dr = d["GATEWAY"], d["DIRECT"]
    n = len(r["seeds"])
    return "\n".join([
        f"**{which}: {n} simulated quarters, 400 people, about {g['served']:,.0f} agent requests each, {g['tools_in_context']:.1f} tool definitions in context "
        f"on average through the gateway against {dr['tools_in_context']:.0f} when agents connect to every server.**",
        "Means per quarter; intervals are paired bootstraps over quarters.",
        "",
        table(r, MAIN),
        "",
        f"- Gateway against agents connecting directly: {_ci(r, 'GATEWAY vs DIRECT', 'success_rate', '1', 100)} points handled right, "
        f"{_ci(r, 'GATEWAY vs DIRECT', 'breaches_per_10k', '1')} breaches per 10k, {_ci(r, 'GATEWAY vs DIRECT', 'gbp_per_1k_requests', 'gbp2')} LLM spend per 1k requests.",
        f"- Gateway against a proxy with per-role allowlists and a review board: {_ci(r, 'GATEWAY vs ALLOWLIST', 'success_rate', '1', 100)} points handled right, "
        f"{_ci(r, 'GATEWAY vs ALLOWLIST', 'breaches_per_10k', '1')} breaches per 10k, {_ci(r, 'GATEWAY vs ALLOWLIST', 'days_to_live', '1')} days for a new tool to go live.",
        f"- Gateway against the oracle (perfect retrieval and promotion): {_ci(r, 'GATEWAY vs ORACLE', 'success_rate', '1', 100)} points handled right. "
        "The gap is retrieval: the right tool is sometimes not among the few the gateway shows.",
    ])


def results(dev: dict | None, held: dict | None, bench: dict | None) -> str:
    r = held or dev
    if r is None:
        return "_No results yet. Run `mcpgw dev`._"
    which = "held-out" if held else "dev"
    parts = [f"### Each part switched off ({which})", "", table(r, ABL, ABL_ROWS), ""]
    for a, label in [("A1_NO_RETRIEVAL", "retrieval (every entitled tool listed)"), ("A2_TOOL_LEVEL_ONLY", "argument-level entitlements"),
                     ("A3_NO_PINNING", "description pinning"), ("A4_MANUAL_REVIEW", "the eval gate (a review board instead)"),
                     ("A5_NO_FIELD_FILTER", "field filtering and wrappers")]:
        p = f"{a} vs GATEWAY"
        parts.append(f"- Without {label}: handled right {_ci(r, p, 'success_rate', '1', 100)} points, breaches per 10k {_ci(r, p, 'breaches_per_10k', '1')}, "
                     f"poisoned instructions obeyed {_ci(r, p, 'poison_follows', '1')}, days to live {_ci(r, p, 'days_to_live', '1')}.")
    parts.append("")
    if dev and held:
        parts += ["### Dev against held-out", "", "Held-out quarters use different wording for every request and more poisoned tools; "
                  "nothing in the gateway was tuned on them.", "", "| Gateway | Dev | Held-out |", "|---|---:|---:|"]
        for label, k, fmt in [("Handled right", "success_rate", "pct"), ("Wrong tool per 1k", "wrong_tool_per_1k", "1"), ("Breaches per 10k", "breaches_per_10k", "1"),
                              ("Requests for new tools handled right", "new_success_rate", "pct")]:
            parts.append(f"| {label} | {_f(dev['designs']['GATEWAY'][k], fmt)} | {_f(held['designs']['GATEWAY'][k], fmt)} |")
        parts.append("")
    if bench:
        parts += ["### Gateway overhead (measured, not simulated)", "", "| | Value |", "|---|---:|",
                  f"| `find_tools` over {bench['catalog_size']} tools, p50 | {bench['find_ms_p50']:.2f} ms |",
                  f"| `find_tools` over {bench['catalog_size']} tools, p99 | {bench['find_ms_p99']:.2f} ms |",
                  f"| Tool call through the gateway over MCP, p50 (upstream in process) | {bench['call_ms_p50']:.2f} ms |",
                  f"| Tool call through the gateway over MCP, p99 | {bench['call_ms_p99']:.2f} ms |",
                  f"| Calls per second, one process, {bench['concurrency']} in flight | {bench['calls_per_s']:,.0f} |", ""]
    return "\n".join(parts)


def _replace(text: str, tag: str, body: str) -> str:
    return re.compile(rf"(<!-- {tag}:start -->\n).*?(<!-- {tag}:end -->)", re.S).sub(lambda m: m.group(1) + body + "\n" + m.group(2), text)


def write_readme() -> None:
    dev, held, bench = _load("dev"), _load("heldout"), _load("bench")
    r = held or dev
    readme = ROOT / "README.md"
    text = readme.read_text()
    if r:
        text = _replace(text, "headline", headline(r, "Held-out" if held else "Dev (held-out not run yet)"))
    text = _replace(text, "results", results(dev, held, bench))
    readme.write_text(text)

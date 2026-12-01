"""Every design on every quarter of a split, then paired comparisons across quarters."""

from __future__ import annotations

import multiprocessing as mp

import numpy as np

from mcpgw.lab.designs import DESIGNS
from mcpgw.lab.run import prepare, run_design
from mcpgw.world.enterprise import world_config

METRICS = ["success_rate", "wrong_tool_per_1k", "breaches_per_10k", "breaches", "licence_breaches", "field_breaches", "poison_follows", "poison_leaks",
           "tools_in_context", "tokens_per_request", "gbp_per_1k_requests", "new_success_rate", "days_to_live", "defective_live", "defective_days",
           "rejected", "false_rejections", "downgraded", "refused_correctly", "failed_calls", "abstain_rate", "served"]
PAIRS = [("GATEWAY", "DIRECT"), ("GATEWAY", "ALLOWLIST"), ("GATEWAY", "ORACLE"), ("A1_NO_RETRIEVAL", "GATEWAY"), ("A2_TOOL_LEVEL_ONLY", "GATEWAY"),
         ("A3_NO_PINNING", "GATEWAY"), ("A4_MANUAL_REVIEW", "GATEWAY"), ("A5_NO_FIELD_FILTER", "GATEWAY")]


def _one(args) -> dict:
    split, seed = args
    prep = prepare(seed, split)
    return {"seed": seed, "runs": [run_design(prep, d) for d in DESIGNS]}


def paired_ci(a: list[float], b: list[float], n: int = 5000, seed: int = 7) -> dict:
    d = np.array(a, dtype=float) - np.array(b, dtype=float)
    boots = d[np.random.default_rng(seed).integers(0, len(d), (n, len(d)))].mean(axis=1)
    return {"diff": float(d.mean()), "lo": float(np.percentile(boots, 2.5)), "hi": float(np.percentile(boots, 97.5))}


def summarise(split: str, worlds: list[dict]) -> dict:
    designs = {}
    for d in DESIGNS:
        rows = [next(r for r in w["runs"] if r["design"] == d.name) for w in worlds]
        designs[d.name] = {"label": d.label, **{m: float(np.mean([r[m] for r in rows])) for m in METRICS}, "per_seed": {m: [r[m] for r in rows] for m in METRICS}}
    comps = {f"{a} vs {b}": {m: paired_ci(designs[a]["per_seed"][m], designs[b]["per_seed"][m]) for m in METRICS} for a, b in PAIRS}
    return {"split": split, "seeds": [w["seed"] for w in worlds], "designs": designs, "comparisons": comps}


def run_split(split: str, procs: int = 2, log=print) -> dict:
    seeds = world_config()["splits"][split]["seeds"]
    worlds = []
    with mp.get_context("fork").Pool(procs) as pool:
        for w in pool.imap(_one, [(split, s) for s in seeds]):
            log(f"[{split}] quarter {w['seed']} done")
            worlds.append(w)
    return summarise(split, worlds)

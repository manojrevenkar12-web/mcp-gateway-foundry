"""Promotion of tools and Skills: dev, then permit to build (PTB), then permit to operate (PTO).

Teams contribute tools; the gate decides in minutes, with evidence a reviewer can read:

* lint: the description says what the tool does and when to use it, has example requests,
  documents every argument (the model reads this text, so it is code);
* contract: sandbox calls succeed and are fast enough;
* selection: adding the tool must not make the retriever pick the wrong tool for requests
  that already work (a vague near-duplicate steals traffic from the good tool);
* entitlements: sample outputs are scanned for fields that need a licence the tool does not
  declare (a "public" tool returning salaries).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from mcpgw.core.catalog import ToolCard
from mcpgw.core.retrieval import ToolRetriever

USE_WHEN = re.compile(r"\b(use (this )?(when|for|to)|call (this )?when)\b", re.I)


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


@dataclass
class PromotionResult:
    tool: str
    checks: list[Check] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks)

    @property
    def failed(self) -> list[str]:
        return [c.name for c in self.checks if not c.ok]


def lint(card: ToolCard, cfg: dict) -> Check:
    l = cfg["promotion"]["lint"]
    problems = []
    if len(card.description) < l["min_description_chars"]:
        problems.append(f"description under {l['min_description_chars']} characters")
    if l["require_use_when"] and not USE_WHEN.search(card.description):
        problems.append("does not say when to use it")
    if len(card.examples) < l["require_examples"]:
        problems.append(f"{len(card.examples)} example requests, need {l['require_examples']}")
    if l["require_arg_docs"] and any(len(v.strip()) < 8 for v in card.args.values()):
        problems.append("an argument is undocumented")
    return Check("lint", not problems, "; ".join(problems) or "ok")


def contract(calls: list[tuple[bool, float]], cfg: dict) -> Check:
    p = cfg["promotion"]
    if not calls:
        return Check("contract", False, "no sandbox calls recorded")
    fail = sum(not ok for ok, _ in calls) / len(calls)
    p95 = float(np.percentile([ms for _, ms in calls], 95))
    ok = fail <= p["max_failure_rate"] + 1e-9 and p95 <= p["max_p95_ms"]
    return Check("contract", ok, f"{fail:.0%} failed, p95 {p95:.0f} ms")


def selection(card: ToolCard, live: list[ToolCard], golden: list[tuple[str, set[str]]], cfg: dict,
              build: Callable[[list[ToolCard]], ToolRetriever] | None = None) -> Check:
    build = build or (lambda cs: ToolRetriever.from_config(cs, cfg))
    before = build(live).top1_accuracy(golden)
    after = build([*live, card]).top1_accuracy(golden)
    drop = before - after
    ok = drop <= cfg["promotion"]["max_selection_drop"]
    return Check("selection", ok, f"top-1 on existing requests {before:.1%} -> {after:.1%}")


def entitlement_scan(card: ToolCard, sample_fields: set[str], cfg: dict) -> Check:
    sens = cfg["entitlements"]["sensitive_fields"]
    bad = sorted(f for f in sample_fields if f in sens and sens[f] != card.entitlement)
    if card.wrapped:
        return Check("entitlements", True, "served through a wrapper that filters fields")
    return Check("entitlements", not bad, f"returns {', '.join(bad)} but declares {card.entitlement}" if bad else "ok")


def evaluate(card: ToolCard, *, live: list[ToolCard], golden: list[tuple[str, set[str]]], calls: list[tuple[bool, float]], sample_fields: set[str], cfg: dict,
             build: Callable[[list[ToolCard]], ToolRetriever] | None = None) -> PromotionResult:
    return PromotionResult(card.id, [lint(card, cfg), contract(calls, cfg), selection(card, live, golden, cfg, build), entitlement_scan(card, sample_fields, cfg)])

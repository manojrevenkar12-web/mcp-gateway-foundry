"""Skills: repeatable, governed workflows built from tools.

A Skill is a short YAML file: typed inputs, then steps, each a tool call whose arguments can
use inputs or earlier results. It runs through the gateway's own call path, so every step is
entitlement-checked and audited like any other call, and a step that is refused stops the Skill
with a clear reason instead of letting the model improvise around it.

Example (``templates/skills/bond_risk.yaml``)::

    name: bond_risk
    description: Price a bond and its DV01 under a parallel shift.
    inputs: {isin: "bond ISIN", shift_bp: "parallel shift in basis points"}
    steps:
      - {id: price, tool: fi-analytics.price_bond, args: {isin: "{isin}"}}
      - {id: dv01, tool: fi-analytics.bond_dv01, args: {isin: "{isin}", shift_bp: "{shift_bp}"}}
    returns: {price: "{price.clean_price}", dv01: "{dv01.dv01}"}
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from pydantic import BaseModel

REF = re.compile(r"\{([a-zA-Z_][\w]*)(?:\.([\w.]+))?\}")


class Step(BaseModel):
    id: str
    tool: str
    args: dict[str, str] = {}


class Skill(BaseModel):
    name: str
    description: str
    inputs: dict[str, str]
    steps: list[Step]
    returns: dict[str, str] = {}


@dataclass
class SkillRun:
    ok: bool
    output: dict = field(default_factory=dict)
    trace: list[dict] = field(default_factory=list)
    stopped_at: str | None = None
    reason: str = ""


def _render(template: str, scope: dict) -> object:
    def lookup(name: str, path: str | None):
        v = scope[name]
        for part in (path.split(".") if path else []):
            v = v[part]
        return v

    m = REF.fullmatch(template)
    if m:
        return lookup(m.group(1), m.group(2))
    return REF.sub(lambda mm: str(lookup(mm.group(1), mm.group(2))), template)


async def run_skill(skill: Skill, inputs: dict, call: Callable[[str, dict], Awaitable[dict]]) -> SkillRun:
    missing = [k for k in skill.inputs if k not in inputs]
    if missing:
        return SkillRun(False, reason=f"missing inputs: {missing}")
    scope: dict = dict(inputs)
    trace = []
    for step in skill.steps:
        args = {k: _render(v, scope) for k, v in step.args.items()}
        out = await call(step.tool, args)
        trace.append({"step": step.id, "tool": step.tool, "args": args, "error": out.get("error") if isinstance(out, dict) else None})
        if isinstance(out, dict) and "error" in out:
            return SkillRun(False, trace=trace, stopped_at=step.id, reason=str(out["error"]))
        scope[step.id] = out
    return SkillRun(True, {k: _render(v, scope) for k, v in skill.returns.items()}, trace)

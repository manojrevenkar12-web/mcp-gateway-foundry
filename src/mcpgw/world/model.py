"""How the simulated model picks a tool from the definitions in its context. Hidden from the gateway.

The right tool is easier to pick when it is well described. Every other tool in context is a
chance to pick wrong, more so for tools from the same family (another pricing tool), and the
chance grows with the number of tools in context. If nothing fits, the model may say so.
"""

from __future__ import annotations

from mcpgw.world.enterprise import WTool


def choose(shown: list[WTool], cap: str, family: str, mw: dict, u: float) -> WTool | None:
    dil = 1 + mw["dilution_per_tool"] * len(shown)
    weights = []
    for t in shown:
        if t.cap == cap:
            weights.append(mw["quality_weight"][t.quality])
        elif t.family == family:
            weights.append(mw["same_family_confusion"] * dil)
        else:
            weights.append(mw["other_confusion"] * dil)
    total = sum(weights) + mw["abstain"]
    x = u * total
    for t, w in zip(shown, weights, strict=True):
        if x < w:
            return t
        x -= w
    return None

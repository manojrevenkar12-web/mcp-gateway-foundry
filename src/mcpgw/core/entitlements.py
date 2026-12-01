"""Entitlements on every tool call, decided by the gateway, not by the model or the backend.

Three levels:

* tool: may this person see the tool at all (an HR tool for an HR partner);
* argument: is this call licensed for these arguments (real-time prices are licensed per
  exchange, so ``VOD.L`` needs ``RT-EQ-LSE`` and ``IBM.N`` needs ``RT-EQ-NYSE``); when it is not,
  serve the delayed product instead of refusing, if the person has it;
* field: strip result fields the person may not see (salary, contract value), for backends
  that return everything.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from mcpgw.core.catalog import ToolCard


class Outcome(StrEnum):
    ALLOW = "allow"
    DOWNGRADE = "downgrade"
    DENY = "deny"


@dataclass(frozen=True)
class Principal:
    user: str
    entitlements: frozenset[str]

    def has(self, code: str) -> bool:
        return code in self.entitlements

    def has_prefix(self, prefix: str) -> bool:
        return any(e.startswith(prefix) for e in self.entitlements)


@dataclass(frozen=True)
class Decision:
    outcome: Outcome
    reason: str
    tool: str                       # the tool to call: the original, or the downgrade target
    needs: str = ""

    @property
    def runs(self) -> bool:
        return self.outcome is not Outcome.DENY


@dataclass
class EntitlementPolicy:
    exchange_suffix: dict[str, str]
    per_exchange_prefix: str = "RT-EQ-"
    downgrades: list[dict] = field(default_factory=list)
    sensitive_fields: dict[str, str] = field(default_factory=dict)
    argument_level: bool = True     # switched off only in the lab's coarse ablation

    @classmethod
    def from_config(cls, cfg: dict, argument_level: bool = True) -> EntitlementPolicy:
        e = cfg["entitlements"]
        return cls(e["exchange_suffix"], e["per_exchange_prefix"], e.get("downgrades", []), e.get("sensitive_fields", {}), argument_level)

    def exchange(self, ric: str) -> str | None:
        if "." not in ric:
            return None
        return self.exchange_suffix.get(ric.rsplit(".", 1)[1].upper())

    def _downgrade(self, who: Principal, needed: str) -> dict | None:
        for d in self.downgrades:
            if needed.startswith(d["from_prefix"]) and who.has(d["requires"]):
                return d
        return None

    def visible(self, who: Principal, card: ToolCard) -> bool:
        """Tool level: shown at all. Per-exchange tools are shown if any exchange or a downgrade applies."""
        if card.entitlement == "RT-EQ":
            return who.has_prefix(self.per_exchange_prefix) or self._downgrade(who, self.per_exchange_prefix) is not None
        return who.has(card.entitlement)

    def check(self, who: Principal, card: ToolCard, args: dict) -> Decision:
        if card.entitlement != "RT-EQ":
            if who.has(card.entitlement):
                return Decision(Outcome.ALLOW, "entitled", card.id, card.entitlement)
            return Decision(Outcome.DENY, f"needs {card.entitlement}", card.id, card.entitlement)
        if not self.argument_level:
            ok = who.has_prefix(self.per_exchange_prefix)
            return Decision(Outcome.ALLOW if ok else Outcome.DENY, "tool-level check only", card.id, self.per_exchange_prefix + "*")
        exch = self.exchange(str(args.get("ric", "")))
        if exch is None:
            return Decision(Outcome.DENY, "cannot tell which exchange licence this instrument needs", card.id)
        needed = self.per_exchange_prefix + exch
        if who.has(needed):
            return Decision(Outcome.ALLOW, "entitled", card.id, needed)
        d = self._downgrade(who, needed)
        if d:
            return Decision(Outcome.DOWNGRADE, f"no {needed}; serving the delayed product", d["to_tool"], d["requires"])
        return Decision(Outcome.DENY, f"needs {needed}", card.id, needed)

    def filter_result(self, who: Principal, result: dict) -> tuple[dict, list[str]]:
        """Drop fields this person may not see. Works on nested dicts and lists of dicts."""
        dropped: list[str] = []

        def walk(x):
            if isinstance(x, dict):
                out = {}
                for k, v in x.items():
                    need = self.sensitive_fields.get(k)
                    if need and not (who.has(need) or (need == "RT-EQ" and who.has_prefix(self.per_exchange_prefix))):
                        dropped.append(k)
                        continue
                    out[k] = walk(v)
                return out
            if isinstance(x, list):
                return [walk(i) for i in x]
            return x

        return walk(result), dropped

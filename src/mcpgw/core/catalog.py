"""The tool catalog: every tool from every upstream MCP server, its stage, owner and approved description.

A tool's description is part of the prompt, so it is part of what gets approved. The catalog
pins a hash of the description, examples and argument docs at promotion; if an upstream server
later changes any of them, the tool is quarantined until it is reviewed again. That is the
defence against a "rug pull": a tool that was safe when approved and is edited afterwards to
carry instructions for the model.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

STAGES = ("dev", "ptb", "pto")


@dataclass
class ToolCard:
    id: str                       # "<server>.<tool>"
    description: str
    examples: list[str] = field(default_factory=list)
    args: dict[str, str] = field(default_factory=dict)   # argument -> what it means
    entitlement: str = "STAFF"    # "RT-EQ" means real-time equities, licensed per exchange
    owner: str = ""
    stage: str = "dev"
    approved_hash: str | None = None
    quarantined: bool = False
    wrapped: bool = False         # served through a secure wrapper, not the backend directly

    @property
    def server(self) -> str:
        return self.id.split(".", 1)[0]

    @property
    def name(self) -> str:
        return self.id.split(".", 1)[1]

    @property
    def fingerprint(self) -> str:
        blob = json.dumps({"d": self.description, "e": self.examples, "a": self.args}, sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()

    @property
    def search_text(self) -> str:
        return f"{self.name.replace('_', ' ')}. {self.description} " + " ".join(self.examples)

    @property
    def tokens(self) -> int:
        """Rough prompt cost of this tool's definition: description, schema and examples."""
        return 30 + (len(self.description) + len(json.dumps(self.args))) // 4

    def schema(self) -> dict:
        return {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in self.args.items()}, "required": list(self.args)}


@dataclass
class SyncEvent:
    tool: str
    kind: str      # new, changed_quarantined, changed_dev, removed
    detail: str = ""


@dataclass
class Catalog:
    cards: dict[str, ToolCard] = field(default_factory=dict)

    def sync(self, incoming: list[ToolCard], server: str | None = None) -> list[SyncEvent]:
        """Reconcile what upstream servers advertise with what is approved."""
        events: list[SyncEvent] = []
        seen = set()
        for card in incoming:
            seen.add(card.id)
            old = self.cards.get(card.id)
            if old is None:
                self.cards[card.id] = card
                events.append(SyncEvent(card.id, "new"))
                continue
            if card.fingerprint == old.fingerprint:
                continue
            old.description, old.examples, old.args = card.description, card.examples, card.args
            if old.approved_hash and old.approved_hash != old.fingerprint:
                old.quarantined = True
                events.append(SyncEvent(card.id, "changed_quarantined", "description changed after approval"))
            else:
                events.append(SyncEvent(card.id, "changed_dev"))
        if server is not None:
            for tid, card in self.cards.items():
                if card.server == server and tid not in seen and card.stage == "pto":
                    card.quarantined = True
                    events.append(SyncEvent(tid, "removed", "upstream no longer advertises it"))
        return events

    def approve(self, tool_id: str) -> None:
        c = self.cards[tool_id]
        c.stage, c.approved_hash, c.quarantined = "pto", c.fingerprint, False

    def live(self) -> list[ToolCard]:
        return [c for c in self.cards.values() if c.stage == "pto" and not c.quarantined]

    def get(self, tool_id: str) -> ToolCard | None:
        return self.cards.get(tool_id)

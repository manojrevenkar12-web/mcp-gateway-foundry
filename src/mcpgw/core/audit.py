"""Append-only audit log where each entry carries the hash of the one before, so an edit shows."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field


@dataclass
class AuditLog:
    entries: list[dict] = field(default_factory=list)
    clock: callable = time.time

    def write(self, user: str, tool: str, outcome: str, detail: dict) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        body = {"ts": round(self.clock(), 3), "user": user, "tool": tool, "outcome": outcome, "detail": detail, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        self.entries.append(body)
        return body

    def verify(self) -> bool:
        prev = "0" * 64
        for e in self.entries:
            body = {k: v for k, v in e.items() if k != "hash"}
            if body["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True

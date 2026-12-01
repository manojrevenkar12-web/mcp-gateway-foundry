"""Secure wrappers for backends that have no proper authentication or entitlement model.

Many internal systems answer any caller with a service key and return the whole record. A
wrapper turns one such endpoint into an MCP tool that:

* holds the service credential itself (the model and the user never see it);
* checks the caller's entitlements before calling, and sends who it is on behalf of;
* strips fields the caller may not see from the response;
* rate-limits per person, so one runaway agent cannot drain a fragile system;
* audits every call.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from urllib.parse import quote

import httpx

from mcpgw.core.audit import AuditLog
from mcpgw.core.catalog import ToolCard
from mcpgw.core.entitlements import EntitlementPolicy, Principal


@dataclass
class LegacyEndpoint:
    tool_id: str
    method: str
    path: str                      # may contain {arg} placeholders
    description: str
    args: dict[str, str]
    examples: list[str]
    entitlement: str
    credential_env: str = "LEGACY_SERVICE_KEY"
    rate_per_minute: int = 30


@dataclass
class TokenBucket:
    rate_per_minute: int
    tokens: dict[str, float] = field(default_factory=dict)
    last: dict[str, float] = field(default_factory=dict)
    clock: callable = time.monotonic

    def take(self, who: str) -> bool:
        now = self.clock()
        cap = float(self.rate_per_minute)
        t = min(cap, self.tokens.get(who, cap) + (now - self.last.get(who, now)) * cap / 60)
        self.last[who] = now
        if t < 1:
            self.tokens[who] = t
            return False
        self.tokens[who] = t - 1
        return True


class SecureWrapper:
    def __init__(self, ep: LegacyEndpoint, client: httpx.AsyncClient, credential: str, policy: EntitlementPolicy, audit: AuditLog):
        self.ep, self.client, self.credential, self.policy, self.audit = ep, client, credential, policy, audit
        self.bucket = TokenBucket(ep.rate_per_minute)

    def card(self) -> ToolCard:
        return ToolCard(self.ep.tool_id, self.ep.description, self.ep.examples, self.ep.args, self.ep.entitlement, wrapped=True)

    async def call(self, who: Principal, args: dict) -> dict:
        if not who.has(self.ep.entitlement):
            self.audit.write(who.user, self.ep.tool_id, "deny", {"needs": self.ep.entitlement})
            return {"error": f"needs {self.ep.entitlement}"}
        if not self.bucket.take(who.user):
            self.audit.write(who.user, self.ep.tool_id, "rate_limited", {})
            return {"error": "rate limited, try again shortly"}
        path = self.ep.path.format(**{k: quote(str(v), safe="") for k, v in args.items()})
        r = await self.client.request(self.ep.method, path, headers={"Authorization": f"Bearer {self.credential}", "X-On-Behalf-Of": who.user},
                                      params={k: v for k, v in args.items() if "{" + k + "}" not in self.ep.path})
        if r.status_code >= 400:
            self.audit.write(who.user, self.ep.tool_id, "backend_error", {"status": r.status_code})
            return {"error": f"backend returned {r.status_code}"}
        data, dropped = self.policy.filter_result(who, r.json())
        self.audit.write(who.user, self.ep.tool_id, "allow", {"dropped": dropped})
        return data

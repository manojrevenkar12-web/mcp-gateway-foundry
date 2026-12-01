"""Control plane and MCP endpoint in one service.

  GET  /health
  GET  /catalog                    every tool, its stage, owner, entitlement and whether it is quarantined
  POST /contributions              run the promotion gate on a contributed tool; approve it if it passes
  POST /find_tools                 what an agent would see for a request (for debugging and demos)
  POST /call                       call a tool as a person, through every check
  GET  /audit/verify               whether the hash chain is intact
  GET  /metrics                    Prometheus text format
  /mcp                             the MCP endpoint agents connect to (streamable HTTP)

The caller is taken from the ``x-user`` header and looked up in a directory; in production that
header is replaced by the identity provider's token, validated at the ingress.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from mcpgw.core.catalog import ToolCard
from mcpgw.core.entitlements import Principal
from mcpgw.core.gateway import McpGateway
from mcpgw.core.promotion import evaluate


class Contribution(BaseModel):
    id: str
    description: str
    examples: list[str] = []
    args: dict[str, str] = {}
    entitlement: str = "STAFF"
    owner: str
    calls: list[tuple[bool, float]] = []
    sample_fields: list[str] = []


class FindIn(BaseModel):
    query: str


class CallIn(BaseModel):
    tool: str
    arguments: dict = {}


def create_app(gw: McpGateway, directory: Callable[[str], Principal | None], mcp_asgi=None) -> FastAPI:
    app = FastAPI(title="mcp-gateway-foundry", version="0.1.0")

    def who(user: str | None) -> Principal:
        p = directory(user or "")
        if p is None:
            raise HTTPException(401, "unknown caller")
        return p

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "live_tools": len(gw.catalog.live()), "upstreams": sorted(gw.upstreams)}

    @app.get("/catalog")
    def catalog() -> list[dict]:
        return [{"id": c.id, "stage": c.stage, "owner": c.owner, "entitlement": c.entitlement, "quarantined": c.quarantined, "wrapped": c.wrapped}
                for c in sorted(gw.catalog.cards.values(), key=lambda c: c.id)]

    @app.post("/contributions")
    def contribute(body: Contribution) -> dict:
        card = ToolCard(body.id, body.description, body.examples, body.args, body.entitlement, owner=body.owner)
        live = gw.catalog.live()
        res = evaluate(card, live=live, golden=[(ex, {c.id}) for c in live for ex in c.examples], calls=body.calls, sample_fields=set(body.sample_fields), cfg=gw.cfg)
        if res.ok and card.id in gw.catalog.cards:
            gw.approve(card.id)
        return {"tool": card.id, "promoted": res.ok and card.id in gw.catalog.cards, "registered_upstream": card.id in gw.catalog.cards,
                "checks": [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in res.checks]}

    @app.post("/find_tools")
    def find(body: FindIn, x_user: str | None = Header(default=None)) -> dict:
        return {"tools": gw.find_tools(who(x_user), body.query)}

    @app.post("/call")
    async def call(body: CallIn, x_user: str | None = Header(default=None)) -> dict:
        return await gw.call(who(x_user), body.tool, body.arguments)

    @app.get("/audit/verify")
    def audit() -> dict:
        return {"entries": len(gw.audit.entries), "intact": gw.audit.verify()}

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics() -> str:
        lines = [f"# TYPE mcpgw_{k}_total counter\nmcpgw_{k}_total {v}" for k, v in gw.counters.items()]
        lines.append(f"# TYPE mcpgw_live_tools gauge\nmcpgw_live_tools {len(gw.catalog.live())}")
        return "\n".join(lines) + "\n"

    if mcp_asgi is not None:
        app.mount("/mcp", mcp_asgi)
    return app

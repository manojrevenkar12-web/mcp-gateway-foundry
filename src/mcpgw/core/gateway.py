"""The MCP gateway: one MCP endpoint in front of every internal MCP server.

Agents connect to the gateway only. The gateway:

* keeps upstream sessions to each team's MCP server and to secure wrappers, and syncs their
  tool lists into the catalog (new tools start in dev; changed approved tools are quarantined);
* serves two modes to agents:
  - ``search`` (default): two meta-tools, ``find_tools(query)`` and ``use_tool(tool, arguments)``,
    so the model sees a handful of relevant, entitled tools instead of hundreds;
  - ``list``: every live tool the caller is entitled to, for clients that cannot search;
* checks entitlements on every call, at tool, argument and field level, and downgrades
  real-time requests to delayed data when that is what the caller is licensed for;
* audits every decision in a hash-chained log.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

import mcp.types as types
from mcp import ClientSession
from mcp.server.lowlevel import Server

from mcpgw.core.audit import AuditLog
from mcpgw.core.catalog import Catalog, SyncEvent, ToolCard
from mcpgw.core.entitlements import EntitlementPolicy, Outcome, Principal
from mcpgw.core.retrieval import ToolRetriever

Caller = Callable[[str, dict, Principal], Awaitable[dict]]


def card_from_mcp(server: str, tool: types.Tool) -> ToolCard:
    meta = tool.meta or {}
    props = (tool.inputSchema or {}).get("properties", {})
    return ToolCard(id=f"{server}.{tool.name}", description=tool.description or "", examples=list(meta.get("examples", [])),
                    args={k: str(v.get("description", "")) for k, v in props.items()}, entitlement=str(meta.get("entitlement", "STAFF")),
                    owner=str(meta.get("owner", "")))


def _payload(res: types.CallToolResult) -> dict:
    if res.structuredContent is not None:
        out = res.structuredContent
        return out.get("result", out) if isinstance(out, dict) and set(out) == {"result"} else out
    text = "".join(c.text for c in res.content if isinstance(c, types.TextContent))
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"text": text}


@dataclass
class Upstream:
    """One upstream: an MCP client session to a team's server, or an in-process caller (a wrapper)."""

    name: str
    session: ClientSession | None = None
    caller: Caller | None = None
    cards: list[ToolCard] = field(default_factory=list)

    async def list_cards(self) -> list[ToolCard]:
        if self.session is None:
            return self.cards
        return [card_from_mcp(self.name, t) for t in (await self.session.list_tools()).tools]

    async def call(self, tool: str, args: dict, who: Principal) -> dict:
        if self.caller is not None:
            return await self.caller(tool, args, who)
        res = await self.session.call_tool(tool, args, meta={"on_behalf_of": who.user})  # type: ignore[union-attr]
        if res.isError:
            return {"error": _payload(res).get("text", "upstream error")}
        return _payload(res)


class McpGateway:
    def __init__(self, cfg: dict, policy: EntitlementPolicy | None = None, audit: AuditLog | None = None):
        self.cfg = cfg
        self.catalog = Catalog()
        self.policy = policy or EntitlementPolicy.from_config(cfg)
        self.audit = audit or AuditLog()
        self.upstreams: dict[str, Upstream] = {}
        self._retriever: ToolRetriever | None = None
        self.counters = dict.fromkeys(["find_tools", "calls", "denied", "downgraded", "fields_dropped", "quarantined", "upstream_errors"], 0)

    async def add_upstream(self, up: Upstream) -> list[SyncEvent]:
        self.upstreams[up.name] = up
        return await self.sync(up.name)

    async def sync(self, name: str) -> list[SyncEvent]:
        events = self.catalog.sync(await self.upstreams[name].list_cards(), server=name)
        self.counters["quarantined"] += sum(e.kind in ("changed_quarantined", "removed") for e in events)
        self._retriever = None
        return events

    def approve(self, tool_id: str) -> None:
        self.catalog.approve(tool_id)
        self._retriever = None

    @property
    def retriever(self) -> ToolRetriever:
        if self._retriever is None:
            self._retriever = ToolRetriever.from_config(self.catalog.live(), self.cfg)
        return self._retriever

    def visible(self, who: Principal) -> list[ToolCard]:
        return [c for c in self.catalog.live() if self.policy.visible(who, c)]

    def find_tools(self, who: Principal, query: str) -> list[dict]:
        self.counters["find_tools"] += 1
        allowed = {c.id for c in self.visible(who)}
        hits = self.retriever.search(query, allowed)
        cards = [self.catalog.cards[h.tool] for h in hits]
        return [{"tool": c.id, "description": c.description, "arguments": c.schema(), "score": round(h.score, 3)} for c, h in zip(cards, hits, strict=True)]

    async def call(self, who: Principal, tool_id: str, args: dict) -> dict:
        self.counters["calls"] += 1
        card = self.catalog.get(tool_id)
        if card is None or card.stage != "pto" or card.quarantined:
            self.audit.write(who.user, tool_id, "deny", {"reason": "not a live tool"})
            self.counters["denied"] += 1
            return {"error": f"{tool_id} is not a live tool"}
        d = self.policy.check(who, card, args)
        if d.outcome is Outcome.DENY:
            self.counters["denied"] += 1
            self.audit.write(who.user, tool_id, "deny", {"reason": d.reason})
            return {"error": d.reason}
        target = d.tool
        if d.outcome is Outcome.DOWNGRADE:
            alt = self.catalog.get(target)
            if alt is None or alt.stage != "pto" or alt.quarantined:   # never fall back to the licensed tool
                self.counters["denied"] += 1
                self.audit.write(who.user, tool_id, "deny", {"reason": f"{d.reason}, but {target} is unavailable"})
                return {"error": f"{d.reason.split(';')[0]}, and the delayed product is unavailable right now"}
            self.counters["downgraded"] += 1
        server, name = target.split(".", 1)
        try:
            out = await self.upstreams[server].call(name, args, who)
        except Exception as e:  # an upstream failure is an answer, not a crash
            self.counters["upstream_errors"] += 1
            self.audit.write(who.user, target, "upstream_error", {"error": type(e).__name__})
            return {"error": f"{target} failed"}
        out, dropped = self.policy.filter_result(who, out if isinstance(out, dict) else {"result": out})
        self.counters["fields_dropped"] += len(dropped)
        self.audit.write(who.user, target, d.outcome.value, {"reason": d.reason, "dropped": dropped})
        if d.outcome is Outcome.DOWNGRADE:
            out = {**out, "notice": d.reason}
        return out


FIND = types.Tool(name="find_tools", description="Find the tools you need for a request. Call this first with the user's request in plain words; "
                  "it returns the few tools you are allowed to use that fit, with their arguments.",
                  inputSchema={"type": "object", "properties": {"query": {"type": "string", "description": "the user's request in plain words"}}, "required": ["query"]})
USE = types.Tool(name="use_tool", description="Call a tool returned by find_tools, with its arguments.",
                 inputSchema={"type": "object", "properties": {"tool": {"type": "string", "description": "tool id from find_tools"},
                                                              "arguments": {"type": "object", "description": "arguments for that tool"}}, "required": ["tool"]})


def build_server(gw: McpGateway, principal: Callable[[], Principal], mode: str = "search") -> Server:
    """The agent-facing MCP server. ``principal`` resolves the caller for the current request."""
    server = Server("mcp-gateway-foundry")

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        if mode == "search":
            return [FIND, USE]
        return [types.Tool(name=c.id.replace(".", "__"), description=c.description, inputSchema=c.schema()) for c in gw.visible(principal())]

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict) -> dict:
        who = principal()
        if name == "find_tools":
            return {"tools": gw.find_tools(who, str(arguments.get("query", "")))}
        if name == "use_tool":
            return await gw.call(who, str(arguments.get("tool", "")), dict(arguments.get("arguments") or {}))
        return await gw.call(who, name.replace("__", ".", 1), arguments)

    return server

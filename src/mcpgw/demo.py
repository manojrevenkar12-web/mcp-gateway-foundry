"""A small working estate for local runs, tests and the benchmark.

Three team MCP servers (real-time prices, delayed prices, fixed-income analytics) and one
legacy HR system with no entitlement model, reached through a secure wrapper. Everything runs
in process: upstream MCP servers are connected over in-memory MCP transports, and the legacy
backend is an httpx mock that returns whole records, salaries included, to anyone with the key.
"""

from __future__ import annotations

import contextlib
from typing import Annotated

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import Field

from mcpgw.core.entitlements import Principal
from mcpgw.core.gateway import McpGateway, Upstream
from mcpgw.core.skills import Skill
from mcpgw.core.wrapper import LegacyEndpoint, SecureWrapper
from mcpgw.paths import gateway_config

RIC = Annotated[str, Field(description="instrument RIC, for example VOD.L or IBM.N")]
ISIN = Annotated[str, Field(description="bond ISIN, for example GB00BM8Z2S21")]
PRICES = {"VOD.L": 71.2, "IBM.N": 231.5, "SAPG.DE": 244.1, "AAPL.O": 228.9}


def pricing_rt() -> FastMCP:
    m = FastMCP("pricing-rt")

    @m.tool(description="Real-time quote for one equity: last trade, bid and ask. Use when someone asks how a stock is trading right now.",
            meta={"entitlement": "RT-EQ", "owner": "market-data@example.com",
                  "examples": ["what is VOD.L trading at", "live price for IBM", "current bid and ask on SAP"]})
    def realtime_quote(ric: RIC) -> dict:
        p = PRICES.get(ric, 100.0)
        return {"ric": ric, "last_rt": p, "bid_rt": round(p - 0.05, 2), "ask_rt": round(p + 0.05, 2), "delay_minutes": 0}

    return m


def pricing_delayed() -> FastMCP:
    m = FastMCP("pricing-delayed")

    @m.tool(description="Fifteen-minute delayed quote for one equity. Use when real-time data is not needed or not licensed.",
            meta={"entitlement": "DL-EQ", "owner": "market-data@example.com",
                  "examples": ["delayed price for VOD.L", "price of IBM fifteen minutes ago", "end of day style quote for SAP"]})
    def delayed_quote(ric: RIC) -> dict:
        return {"ric": ric, "last": PRICES.get(ric, 100.0), "delay_minutes": 15}

    return m


def fi_analytics() -> FastMCP:
    m = FastMCP("fi-analytics")

    @m.tool(description="Clean price and yield of a bond from its ISIN. Use when someone asks what a bond is worth.",
            meta={"entitlement": "FI-ANA", "owner": "fixed-income@example.com", "examples": ["price this gilt", "what is GB00BM8Z2S21 worth", "yield on this bond"]})
    def price_bond(isin: ISIN) -> dict:
        return {"isin": isin, "clean_price": 98.42, "yield": 4.11}

    @m.tool(description="DV01 of a bond under a parallel rate shift. Use when someone asks how much a bond moves for a change in rates.",
            meta={"entitlement": "FI-ANA", "owner": "fixed-income@example.com",
                  "examples": ["DV01 of GB00BM8Z2S21", "rate sensitivity under a 25bp shift", "how much does this bond move per basis point"]})
    def bond_dv01(isin: ISIN, shift_bp: Annotated[str, Field(description="parallel shift in basis points, for example 25")] = "1") -> dict:
        return {"isin": isin, "shift_bp": float(shift_bp), "dv01": round(0.0712 * float(shift_bp), 4)}

    return m


HR_RECORDS = {
    "e100": {"id": "e100", "name": "Ada Lovelace", "title": "Head of Quant Research", "manager": "e001", "salary": 182000, "bonus": 40000, "home_address": "1 Example Row"},
    "e001": {"id": "e001", "name": "Charles Babbage", "title": "Chief Data Officer", "manager": None, "salary": 410000, "bonus": 200000, "home_address": "2 Example Row"},
}


def legacy_hr_backend(request: httpx.Request) -> httpx.Response:
    if request.headers.get("Authorization") != "Bearer demo-service-key":
        return httpx.Response(401, json={"error": "bad key"})
    eid = request.url.path.rsplit("/", 1)[-1]
    rec = HR_RECORDS.get(eid)
    return httpx.Response(200, json=rec) if rec else httpx.Response(404, json={"error": "no such employee"})


HR_ENDPOINT = LegacyEndpoint(
    tool_id="people.get_employee", method="GET", path="/employees/{employee_id}",
    description="Look up an employee's name, title and manager. Use when someone asks who a colleague is or who they report to.",
    args={"employee_id": "employee id, for example e100"}, examples=["who is e100's manager", "what is Ada's title", "look up employee e001"],
    entitlement="HR-BASIC")

BOND_RISK = Skill(name="bond_risk", description="Price a bond and its DV01 under a parallel shift.", inputs={"isin": "bond ISIN", "shift_bp": "shift in bp"},
                  steps=[{"id": "price", "tool": "fi-analytics.price_bond", "args": {"isin": "{isin}"}},
                         {"id": "dv01", "tool": "fi-analytics.bond_dv01", "args": {"isin": "{isin}", "shift_bp": "{shift_bp}"}}],
                  returns={"clean_price": "{price.clean_price}", "dv01": "{dv01.dv01}"})

USERS = {
    "equity-analyst": Principal("equity-analyst", frozenset({"RT-EQ-LSE", "DL-EQ", "STAFF"})),
    "fi-analyst": Principal("fi-analyst", frozenset({"FI-ANA", "DL-EQ", "STAFF"})),
    "engineer": Principal("engineer", frozenset({"STAFF", "HR-BASIC"})),
    "hr-partner": Principal("hr-partner", frozenset({"STAFF", "HR-BASIC", "HR-SENSITIVE"})),
}


@contextlib.asynccontextmanager
async def demo_gateway(cfg: dict | None = None, approve: bool = True):
    cfg = cfg or gateway_config()
    gw = McpGateway(cfg)
    async with contextlib.AsyncExitStack() as stack:
        for name, factory in (("pricing-rt", pricing_rt), ("pricing-delayed", pricing_delayed), ("fi-analytics", fi_analytics)):
            session = await stack.enter_async_context(create_connected_server_and_client_session(factory()._mcp_server))
            await gw.add_upstream(Upstream(name, session=session))
        client = await stack.enter_async_context(httpx.AsyncClient(transport=httpx.MockTransport(legacy_hr_backend), base_url="http://hr.internal"))
        wrapper = SecureWrapper(HR_ENDPOINT, client, "demo-service-key", gw.policy, gw.audit)

        async def hr_call(tool: str, args: dict, who: Principal) -> dict:
            return await wrapper.call(who, args)

        await gw.add_upstream(Upstream("people", caller=hr_call, cards=[wrapper.card()]))
        if approve:
            for tid in list(gw.catalog.cards):
                gw.approve(tid)
        yield gw

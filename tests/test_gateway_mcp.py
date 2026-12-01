import asyncio

import httpx
from mcp.shared.memory import create_connected_server_and_client_session

from mcpgw.core.api import create_app
from mcpgw.core.gateway import build_server
from mcpgw.core.skills import Skill, run_skill
from mcpgw.demo import BOND_RISK, USERS, demo_gateway


def run(coro):
    return asyncio.run(coro)


def test_agents_see_two_meta_tools_and_get_entitled_results():
    async def go():
        async with demo_gateway() as gw:
            server = build_server(gw, lambda: USERS["equity-analyst"])
            async with create_connected_server_and_client_session(server) as c:
                names = [t.name for t in (await c.list_tools()).tools]
                found = (await c.call_tool("find_tools", {"query": "live price for Vodafone"})).structuredContent["tools"]
                lse = (await c.call_tool("use_tool", {"tool": "pricing-rt.realtime_quote", "arguments": {"ric": "VOD.L"}})).structuredContent
                nyse = (await c.call_tool("use_tool", {"tool": "pricing-rt.realtime_quote", "arguments": {"ric": "IBM.N"}})).structuredContent
                bond = (await c.call_tool("use_tool", {"tool": "fi-analytics.price_bond", "arguments": {"isin": "GB00BM8Z2S21"}})).structuredContent
            return names, found, lse, nyse, bond, gw

    names, found, lse, nyse, bond, gw = run(go())
    assert names == ["find_tools", "use_tool"]
    assert found[0]["tool"] == "pricing-rt.realtime_quote" and all(f["tool"] != "fi-analytics.price_bond" for f in found)
    assert lse["delay_minutes"] == 0
    assert nyse["delay_minutes"] == 15 and "RT-EQ-NYSE" in nyse["notice"]
    assert "error" in bond                     # no FI-ANA licence
    assert gw.audit.verify() and gw.counters["downgraded"] == 1


def test_list_mode_shows_only_entitled_tools():
    async def go():
        async with demo_gateway() as gw:
            async with create_connected_server_and_client_session(build_server(gw, lambda: USERS["fi-analyst"], mode="list")) as c:
                return sorted(t.name for t in (await c.list_tools()).tools)

    names = run(go())
    assert "fi-analytics__price_bond" in names and "pricing-delayed__delayed_quote" in names and "people__get_employee" not in names


def test_wrapper_strips_salary_and_checks_entitlement():
    async def go():
        async with demo_gateway() as gw:
            eng = await gw.call(USERS["engineer"], "people.get_employee", {"employee_id": "e100"})
            hr = await gw.call(USERS["hr-partner"], "people.get_employee", {"employee_id": "e100"})
            fi = await gw.call(USERS["fi-analyst"], "people.get_employee", {"employee_id": "e100"})
            return eng, hr, fi

    eng, hr, fi = run(go())
    assert eng["manager"] == "e001" and "salary" not in eng and "home_address" not in eng
    assert hr["salary"] == 182000
    assert "error" in fi


def test_upstream_tools_start_in_dev_until_promoted():
    async def go():
        async with demo_gateway(approve=False) as gw:
            out = await gw.call(USERS["equity-analyst"], "pricing-rt.realtime_quote", {"ric": "VOD.L"})
            return out, gw.find_tools(USERS["equity-analyst"], "live price")

    out, found = run(go())
    assert "not a live tool" in out["error"] and found == []


def test_skill_runs_through_the_gateway_and_stops_on_refusal():
    async def go():
        async with demo_gateway() as gw:
            ok = await run_skill(BOND_RISK, {"isin": "GB00BM8Z2S21", "shift_bp": "25"}, lambda t, a: gw.call(USERS["fi-analyst"], t, a))
            refused = await run_skill(BOND_RISK, {"isin": "GB00BM8Z2S21", "shift_bp": "25"}, lambda t, a: gw.call(USERS["engineer"], t, a))
            return ok, refused

    ok, refused = run(go())
    assert ok.ok and ok.output == {"clean_price": 98.42, "dv01": 1.78}
    assert not refused.ok and refused.stopped_at == "price" and "FI-ANA" in refused.reason
    assert not run(run_skill(Skill(**BOND_RISK.model_dump()), {"isin": "x"}, None)).ok


def test_control_plane_contribution_and_metrics():
    async def go():
        async with demo_gateway(approve=False) as gw, httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(gw, USERS.get)), base_url="http://t") as c:
            good = await c.post("/contributions", json={"id": "pricing-rt.realtime_quote", "owner": "md@example.com", "entitlement": "RT-EQ",
                                                  "description": gw.catalog.cards["pricing-rt.realtime_quote"].description,
                                                  "examples": gw.catalog.cards["pricing-rt.realtime_quote"].examples,
                                                  "args": {"ric": "instrument RIC, for example VOD.L"}, "calls": [[True, 120.0]] * 40, "sample_fields": ["ric", "last_rt"]})
            vague = await c.post("/contributions", json={"id": "desk.px", "owner": "x@example.com", "description": "Gets price.", "calls": [[True, 1.0]] * 40})
            call = await c.post("/call", headers={"x-user": "equity-analyst"}, json={"tool": "pricing-rt.realtime_quote", "arguments": {"ric": "VOD.L"}})
            good, vague, call = good.json(), vague.json(), call.json()
            return (good, vague, call, (await c.get("/catalog")).json(), (await c.get("/metrics")).text, (await c.get("/audit/verify")).json(),
                    (await c.post("/call", json={"tool": "x"})).status_code)

    good, vague, call, catalog, metrics, audit, unauth = run(go())
    assert good["promoted"] and not vague["promoted"] and any(ch["name"] == "lint" and not ch["ok"] for ch in vague["checks"])
    assert call["delay_minutes"] == 0
    assert any(t["id"] == "pricing-rt.realtime_quote" and t["stage"] == "pto" for t in catalog)
    assert "mcpgw_calls_total 1" in metrics and audit["intact"] and unauth == 401


def test_downgrade_never_falls_back_to_the_licensed_tool():
    async def go():
        async with demo_gateway() as gw:
            gw.catalog.cards["pricing-delayed.delayed_quote"].quarantined = True
            return await gw.call(USERS["equity-analyst"], "pricing-rt.realtime_quote", {"ric": "IBM.N"})

    out = run(go())
    assert "error" in out and "unavailable" in out["error"]

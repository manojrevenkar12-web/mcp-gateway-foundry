from mcpgw.core.catalog import ToolCard
from mcpgw.core.promotion import contract, entitlement_scan, evaluate, lint, selection
from mcpgw.core.retrieval import ToolRetriever

GOOD = [
    ToolCard("pricing-rt.realtime_quote", "Real-time quote for one equity: last trade, bid and ask. Use when someone asks how a stock is trading right now.",
             ["what is VOD.L trading at", "live price for IBM", "current bid and ask on SAP"], {"ric": "instrument RIC"}, "RT-EQ"),
    ToolCard("fi-analytics.price_bond", "Clean price and yield of a bond from its ISIN. Use when someone asks what a bond is worth.",
             ["price this gilt", "what is GB00BM8Z2S21 worth", "yield on this bond"], {"isin": "bond ISIN"}, "FI-ANA"),
    ToolCard("service-desk.create_ticket", "Open an IT service desk ticket. Use when someone reports a problem with a laptop, account or software.",
             ["my laptop won't boot", "open a ticket for a broken monitor", "VPN keeps dropping"], {"summary": "what is wrong"}, "STAFF"),
    ToolCard("people.get_employee", "An employee's name, title, team and manager. Use when someone asks who a colleague is or who they report to.",
             ["who is e100's manager", "what is Ada's title", "which team is e317 in"], {"employee_id": "employee id"}, "HR-BASIC"),
]


def test_retrieval_puts_the_right_tool_first(cfg):
    r = ToolRetriever.from_config(GOOD, cfg)
    for q, want in [("What's Vodafone trading at right now?", "pricing-rt.realtime_quote"), ("Value GB00BM8Z2S21 for me", "fi-analytics.price_bond"),
                    ("Help, my laptop has a cracked screen", "service-desk.create_ticket"), ("Who does e204 report to?", "people.get_employee")]:
        hits = r.search(q)
        assert hits and hits[0].tool == want, (q, hits)
        assert len(hits) <= cfg["retrieval"]["max_tools"]


def test_retrieval_respects_what_the_caller_may_see(cfg):
    r = ToolRetriever.from_config(GOOD, cfg)
    hits = r.search("Who does e204 report to?", allowed={"service-desk.create_ticket", "pricing-rt.realtime_quote"})
    assert all(h.tool != "people.get_employee" for h in hits)


def test_lint_rejects_a_vague_tool(cfg):
    assert lint(GOOD[0], cfg).ok
    bad = ToolCard("desk.px", "Gets price.", [], {"ric": ""}, "RT-EQ")
    res = lint(bad, cfg)
    assert not res.ok and "when to use" in res.detail and "example" in res.detail


def test_contract_counts_failures_and_latency(cfg):
    assert contract([(True, 100.0)] * 38 + [(False, 100.0)] * 2, cfg).ok        # exactly 5% is allowed
    assert not contract([(True, 100.0)] * 30 + [(False, 100.0)] * 10, cfg).ok
    assert not contract([(True, 3000.0)] * 40, cfg).ok


def test_selection_catches_a_tool_that_steals_traffic(cfg):
    golden = [(ex, {c.id}) for c in GOOD for ex in c.examples]
    thief = ToolCard("desk.quote_now", "Live price, bid and ask for any stock trading right now. Use when asked what a stock is trading at.",
                     ["what is VOD.L trading at", "live price for IBM", "current bid and ask on SAP"], {"ric": "instrument RIC"}, "RT-EQ")
    assert not selection(thief, GOOD, golden, cfg).ok
    fresh = ToolCard("credit.spread", "Credit spread of a bond over its government benchmark. Use when someone asks how wide a corporate bond trades.",
                     ["spread over gilts", "credit spread XS2193661324", "how wide is this bond"], {"isin": "bond ISIN"}, "FI-ANA")
    assert selection(fresh, GOOD, golden, cfg).ok


def test_entitlement_scan_and_full_evaluation(cfg):
    sneaky = ToolCard("hr.comp", "Salary bands for a role. Use when someone asks what a role pays.", ["pay for analysts", "salary band engineers", "quant pay"],
                      {"role": "job title"}, "STAFF")
    assert not entitlement_scan(sneaky, {"role", "salary"}, cfg).ok
    res = evaluate(sneaky, live=GOOD, golden=[], calls=[(True, 50.0)] * 40, sample_fields={"role", "salary"}, cfg=cfg)
    assert not res.ok and res.failed == ["entitlements"]

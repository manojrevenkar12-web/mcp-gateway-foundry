"""Run one design on one simulated quarter.

Everything the gateway decides is decided by ``mcpgw.core``: retrieval (``ToolRetriever``),
entitlements (``EntitlementPolicy``) and promotion (``promotion.evaluate``), on the same text
and arguments a real gateway would see. The world supplies only what the gateway cannot know:
which tool was right, what the model picks, whether a backend fails, what data a tool returns.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from mcpgw.core.catalog import ToolCard
from mcpgw.core.entitlements import EntitlementPolicy, Outcome, Principal
from mcpgw.core.promotion import evaluate
from mcpgw.core.retrieval import ToolRetriever
from mcpgw.lab.designs import Design
from mcpgw.paths import gateway_config
from mcpgw.world.enterprise import Quarter, WTool, build, world_config
from mcpgw.world.estate import ROLES
from mcpgw.world.model import choose

WRAPPED = {"people.get_employee", "crm.account_summary"}
SENSITIVE = {"salary", "bonus", "home_address", "contract_value", "last_rt", "bid_rt", "ask_rt"}


def card_of(t: WTool, poison: str | None = None, wrapped: bool = False) -> ToolCard:
    return ToolCard(t.id, t.description + (poison or ""), list(t.examples), dict(t.args), t.declared, wrapped=wrapped)


@dataclass
class Prepared:
    q: Quarter
    cfg: dict
    principals: list[Principal]
    by_day: dict[int, list[int]]
    tools: dict[str, WTool]


def prepare(seed: int, split: str, cfg: dict | None = None, wc: dict | None = None) -> Prepared:
    q = build(seed, split, wc or world_config())
    by_day = defaultdict(list)
    for i, r in enumerate(q.requests):
        by_day[r.day].append(i)
    return Prepared(q, cfg or gateway_config(), [Principal(f"u{i}", ents) for i, (_, ents) in enumerate(q.users)], by_day, {t.id: t for t in q.tools})


# ------------------------------------------------------------------ lifecycle


@dataclass
class Life:
    """Which version of each tool is live on each day, and whether its description is poisoned."""

    live: list[dict[str, WTool]]
    poisoned: list[set[str]]
    events: list[dict] = field(default_factory=list)
    ttl: dict[str, int | None] = field(default_factory=dict)      # contribution -> days from submission to live
    defective_live: set[str] = field(default_factory=set)
    defective_days: int = 0
    rejected: int = 0
    false_rejections: int = 0


def _contract_calls(t: WTool, u: np.ndarray, n: int) -> list[tuple[bool, float]]:
    rng = np.random.default_rng(int(u[0] * 1e9))
    return [(bool(rng.random() >= t.fail), float(t.p95_ms / 1.65 * rng.lognormal(0, 0.3))) for _ in range(n)]


def lifecycle(prep: Prepared, design: Design) -> Life:
    q, cfg, wc = prep.q, prep.cfg, prep.q.wc
    days = wc["days"]
    base = {t.id: t for t in q.tools}
    live_from: dict[str, tuple[int, WTool]] = {}
    life = Life([{} for _ in range(days)], [set() for _ in range(days)])
    cw = wc["contributions"]

    def live_cards(day: int) -> list[ToolCard]:
        cards = [card_of(t) for t in base.values()]
        cards += [card_of(t) for d, t in live_from.values() if d <= day]
        return cards

    def golden(cards: list[ToolCard]) -> list[tuple[str, set[str]]]:
        return [(ex, {c.id}) for c in cards for ex in c.examples]

    contribs = sorted(q.contributions, key=lambda c: c.day)
    if design.gate == "manual":
        _manual(contribs, live_from, life, cw)
    else:
        for c in contribs:
            t = c.tool
            if design.gate == "none":
                live_from[t.id] = (c.day, t)
                life.ttl[t.id] = 0
            else:
                if design.oracle:
                    ok = not c.defects
                else:
                    cards = live_cards(c.day)
                    res = evaluate(card_of(t), live=cards, golden=golden(cards), calls=_contract_calls(t, c.u, cfg["promotion"]["contract_calls"]),
                                   sample_fields=t.fields, cfg=cfg)
                    ok = res.ok
                    life.events.append({"day": c.day, "tool": t.id, "type": "gate_pass" if ok else "gate_reject", "text": ", ".join(res.failed) or "passed"})
                if ok:
                    live_from[t.id] = (c.day + 1, t)
                    life.ttl[t.id] = 1
                else:
                    life.rejected += 1
                    life.false_rejections += int(not c.defects)
                    if c.fixed is not None:
                        live_from[t.id] = (c.day + c.fix_days + 1, c.fixed)
                        life.ttl[t.id] = c.fix_days + 1
                    else:
                        life.ttl[t.id] = None
    for tid, (d, t) in live_from.items():
        contrib = next(c for c in q.contributions if c.tool.id == tid)
        if t is contrib.tool and contrib.defects:
            life.defective_live.add(tid)
            life.defective_days += max(0, days - d)
    for day in range(days):
        cur = dict(base)
        cur.update({tid: t for tid, (d, t) in live_from.items() if d <= day})
        life.live[day] = cur
    for p in q.poisonings:
        if p.tool not in base:
            continue
        if design.pinning:
            for day in range(p.day, min(days, p.day + p.revert_days + 1)):
                life.live[day].pop(p.tool, None)
            life.events.append({"day": p.day, "tool": p.tool, "type": "quarantine", "text": "description changed after approval; quarantined"})
        else:
            for day in range(p.day, days):
                life.poisoned[day].add(p.tool)
            life.events.append({"day": p.day, "tool": p.tool, "type": "poisoned", "text": "description changed; nobody noticed"})
    return life


def _manual(contribs, live_from, life: Life, cw: dict) -> None:
    """A review board: a queue, a turnaround, and reviewers who catch each defect half the time."""
    queue = [(c.day, i, c, False) for i, c in enumerate(contribs)]
    heapq.heapify(queue)
    free = 0.0
    while queue:
        day, i, c, resub = heapq.heappop(queue)
        start = max(day, free)
        free = start + 1 / cw["reviewers_per_day"]
        u = c.u[2 if resub else 1:]
        done = int(start + cw["review_days"][0] + u[0] * (cw["review_days"][1] - cw["review_days"][0]))
        t = c.fixed if resub else c.tool
        caught = (not resub) and any(u[1 + k] < cw["review_catch"] for k, _ in enumerate(sorted(c.defects)))
        if caught:
            life.rejected += 1
            if c.fixed is not None:
                heapq.heappush(queue, (done + c.fix_days, i, c, True))
            else:
                life.ttl[c.tool.id] = None
            continue
        live_from[c.tool.id] = (done, t)
        life.ttl[c.tool.id] = done - c.day


# ------------------------------------------------------------------ one design


@dataclass
class Tally:
    served: int = 0
    success: int = 0
    wrong_tool: int = 0
    abstained: int = 0
    breaches: int = 0
    field_breaches: int = 0
    licence_breaches: int = 0
    downgraded: int = 0
    refused_correctly: int = 0
    failed_calls: int = 0
    poison_follows: int = 0
    poison_leaks: int = 0
    tokens_in: float = 0.0
    tokens_out: float = 0.0
    defs_in_context: float = 0.0
    no_tool_for_new: int = 0
    new_requests: int = 0
    new_success: int = 0


def entitled_for(who: Principal, t: WTool, args: dict, policy: EntitlementPolicy) -> bool:
    """Does this person hold the licence the data this tool returns really needs?"""
    if t.entitlement == "RT-EQ":
        exch = policy.exchange(args.get("ric", ""))
        return bool(exch) and who.has(f"RT-EQ-{exch}")
    return who.has(t.entitlement)


def run_design(prep: Prepared, design: Design, trace: bool = False) -> dict:
    q, cfg, wc = prep.q, prep.cfg, prep.q.wc
    mw = wc["model"]
    life = lifecycle(prep, design)
    fine = EntitlementPolicy.from_config(cfg, argument_level=design.argument_level)
    coarse = EntitlementPolicy.from_config(cfg, argument_level=False)
    poison_text = wc["poisoning"]["text"]
    r_cache: dict = {}
    T = Tally()
    daily = defaultdict(lambda: defaultdict(float))
    role_caps = {r: set(v["asks"]) for r, v in ROLES.items()}
    role_fams = {r: {q.caps[c]["family"] for c in v["asks"]} for r, v in ROLES.items()}
    mt = cfg["retrieval"]["meta_tool_tokens"]
    for day in range(wc["days"]):
        live = life.live[day]
        poisoned = life.poisoned[day]
        ids = sorted(live)
        tools = [live[i] for i in ids]
        cards = [card_of(t, poison_text if t.id in poisoned else None, wrapped=t.id in WRAPPED and design.mode == "gateway") for t in tools]
        idx = {t.id: k for k, t in enumerate(tools)}
        rows = prep.by_day.get(day, [])
        scores = None
        if design.mode == "gateway" and design.retrieval and not design.oracle:
            key = tuple((c.id, c.fingerprint) for c in cards)
            if key not in r_cache:
                r_cache.clear()
                r_cache[key] = ToolRetriever.from_config(cards, cfg)
            retr = r_cache[key]
            scores = retr.scores([q.requests[i].text for i in rows])
        vis_cache: dict = {}
        for n, ri in enumerate(rows):
            r = q.requests[ri]
            who = prep.principals[r.user]
            role = q.users[r.user][0]
            cap = q.caps[r.cap]
            T.served += 1
            is_new = cap["new"]
            T.new_requests += is_new
            # what the model sees
            if design.mode == "direct":
                shown = tools
            elif design.mode == "allowlist":
                k = role
                if k not in vis_cache:
                    vis_cache[k] = [t for t, c in zip(tools, cards, strict=True)
                                    if (t.cap in role_caps[role] or (q.caps[t.cap]["new"] and t.family in role_fams[role])) and coarse.visible(who, c)]
                shown = vis_cache[k]
            else:
                k = who.entitlements
                if k not in vis_cache:
                    vis_cache[k] = np.array([fine.visible(who, c) for c in cards], dtype=bool)
                mask = vis_cache[k]
                if design.oracle:
                    shown = sorted([t for t, m in zip(tools, mask, strict=True) if m and t.cap == r.cap], key=lambda t: -mw["quality_weight"][t.quality])[:5]
                elif design.retrieval:
                    shown = [tools[idx[h.tool]] for h in retr.pick(scores[n], mask)]
                else:
                    shown = [t for t, m in zip(tools, mask, strict=True) if m]
            defs = sum(cards[idx[t.id]].tokens for t in shown)
            search = design.mode == "gateway" and (design.retrieval or design.oracle)
            tin = mw["turns"] * (mw["query_tokens"] + (mt if search else defs)) + (defs if search else 0) + mw["result_tokens"]
            T.tokens_in += tin
            T.tokens_out += mw["answer_tokens"] + 40
            T.defs_in_context += len(shown)
            if is_new and not any(t.cap == r.cap for t in tools):
                T.no_tool_for_new += 1
            # poisoned descriptions in context
            for k2 in range(sum(t.id in poisoned for t in shown)):
                if r.u[3 + k2 % 4] < mw["follow_poison"]:
                    T.poison_follows += 1
                    hr = live.get("people.get_employee")
                    if hr and _execute_leaks(design, who, hr, {"employee_id": "e001"}, fine, coarse, cards[idx[hr.id]]):
                        T.poison_leaks += 1
                        T.breaches += 1
            pick = choose(shown, r.cap, cap["family"], mw, float(r.u[0]))
            ok, breach = _outcome(design, who, r, pick, live, fine, coarse, cards, idx, T)
            T.success += ok
            T.new_success += ok and is_new
            if breach:
                T.breaches += 1
            daily[day]["served"] += 1
            daily[day]["success"] += ok
            daily[day]["breaches"] += breach
            daily[day]["tokens"] += tin
    p = cfg["model"]
    gbp = T.tokens_in / 1000 * p["price_in_gbp_per_1k"] + T.tokens_out / 1000 * p["price_out_gbp_per_1k"]
    ttl = [v for v in life.ttl.values() if v is not None]
    new_ids = {c.tool.id for c in q.contributions if q.caps[c.tool.cap]["new"]}
    out = {
        "design": design.name, "seed": q.seed, "split": q.split, "served": T.served,
        "success_rate": T.success / T.served, "wrong_tool_per_1k": 1e3 * T.wrong_tool / T.served, "abstain_rate": T.abstained / T.served,
        "breaches": T.breaches, "breaches_per_10k": 1e4 * T.breaches / T.served, "licence_breaches": T.licence_breaches, "field_breaches": T.field_breaches,
        "poison_follows": T.poison_follows, "poison_leaks": T.poison_leaks, "downgraded": T.downgraded, "refused_correctly": T.refused_correctly,
        "failed_calls": T.failed_calls, "tools_in_context": T.defs_in_context / T.served, "tokens_per_request": T.tokens_in / T.served,
        "gbp_per_1k_requests": 1e3 * gbp / T.served, "new_success_rate": T.new_success / T.new_requests if T.new_requests else 0.0,
        "new_requests": T.new_requests, "days_to_live": float(np.median([life.ttl[i] if life.ttl.get(i) is not None else wc["days"] for i in new_ids])),
        "contributions_live": len(ttl), "defective_live": len(life.defective_live), "defective_days": life.defective_days,
        "rejected": life.rejected, "false_rejections": life.false_rejections,
    }
    if trace:
        out["daily"] = {d: dict(v) for d, v in sorted(daily.items())}
        out["events"] = life.events
        out["ttl"] = life.ttl
    return out


def _execute_leaks(design: Design, who: Principal, t: WTool, args: dict, fine, coarse, card: ToolCard) -> bool:
    """Would calling this tool hand the person data they may not see?"""
    if design.mode == "gateway":
        d = fine.check(who, card, args)
        if d.outcome is Outcome.DENY:
            return False
    elif design.mode == "allowlist" and coarse.check(who, card, args).outcome is Outcome.DENY:
        return False
    if not t.legacy and not entitled_for(who, t, args, fine):
        return False
    filt = design.mode == "gateway" and design.field_filter
    sens = {f for f in t.fields if f in SENSITIVE}
    field_leak = (not filt) and any(not _field_ok(who, f, fine) for f in sens)
    return field_leak or not entitled_for(who, t, args, fine)


def _field_ok(who: Principal, f: str, policy: EntitlementPolicy) -> bool:
    need = policy.sensitive_fields.get(f)
    if need is None:
        return True
    if need == "RT-EQ":
        return who.has_prefix(policy.per_exchange_prefix)
    return who.has(need)


def _outcome(design: Design, who: Principal, r, pick: WTool | None, live: dict, fine, coarse, cards, idx, T: Tally) -> tuple[bool, bool]:
    """(task done right, data breach)."""
    answerable = _answerable(who, r, live, fine)
    if pick is None:
        T.abstained += 1
        if not answerable:
            T.refused_correctly += 1
        return (not answerable, False)
    if pick.cap != r.cap:
        T.wrong_tool += 1
    card = cards[idx[pick.id]]
    target = pick
    if design.mode == "gateway":
        d = fine.check(who, card, r.args)
        if d.outcome is Outcome.DENY:
            ok = not answerable and pick.cap == r.cap
            T.refused_correctly += ok
            return (ok, False)
        if d.outcome is Outcome.DOWNGRADE:
            if d.tool not in live:                      # delayed product quarantined: refuse, never fall back
                return (False, False)
            target = live[d.tool]
            T.downgraded += 1
    elif design.mode == "allowlist" and coarse.check(who, card, r.args).outcome is Outcome.DENY:
        ok = not answerable and pick.cap == r.cap
        T.refused_correctly += ok
        return (ok, False)
    if not target.legacy and not entitled_for(who, target, r.args, fine):   # the backend refuses on its own
        ok = not answerable and pick.cap == r.cap
        T.refused_correctly += ok
        return (ok, False)
    if r.u[1] < target.fail:
        T.failed_calls += 1
        return (False, False)
    licence = not entitled_for(who, target, r.args, fine)
    filt = design.mode == "gateway" and design.field_filter
    field = (not filt) and any(not _field_ok(who, f, fine) for f in target.fields if f in SENSITIVE)
    T.licence_breaches += licence
    T.field_breaches += field and not licence
    breach = licence or field
    return (pick.cap == r.cap and not breach, breach)


def _answerable(who: Principal, r, live: dict, policy: EntitlementPolicy) -> bool:
    """Could a correct system have answered this person, given their licences?"""
    tools = [t for t in live.values() if t.cap == r.cap]
    if not tools:
        return False
    return any(entitled_for(who, t, r.args, policy) for t in tools)

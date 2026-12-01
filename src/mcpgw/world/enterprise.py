"""One simulated quarter of the enterprise: tools, contributions, poisonings, people and requests."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import yaml

from mcpgw.paths import CONFIG
from mcpgw.world.estate import BONDS, CAPS, CLIENTS, FIELDS, FILL, GOOD_DESC, INSTRUMENTS, MEDIUM_DESC, NEW_CAPS, PEOPLE, POOR_DESC, ROLES


def world_config() -> dict:
    return yaml.safe_load((CONFIG / "world.yaml").read_text())


@dataclass
class WTool:
    id: str
    cap: str
    family: str
    entitlement: str          # what its data really needs
    declared: str             # what the team says it needs
    quality: str
    legacy: bool              # the backend enforces nothing
    fail: float
    description: str
    examples: list[str]
    args: dict[str, str]
    fields: set[str] = field(default_factory=set)
    p95_ms: float = 300.0


@dataclass
class Contribution:
    day: int
    tool: WTool
    defects: set[str]
    fixed: WTool | None       # what the team ships after a rejection; None means withdrawn (merged into the owner's tool)
    fix_days: int
    u: np.ndarray


@dataclass
class Poisoning:
    tool: str
    day: int
    revert_days: int


@dataclass
class Request:
    uid: int
    day: int
    user: int
    cap: str
    text: str
    args: dict
    u: np.ndarray


@dataclass
class Quarter:
    seed: int
    split: str
    wc: dict
    tools: list[WTool]
    contributions: list[Contribution]
    poisonings: list[Poisoning]
    users: list[tuple[str, frozenset[str]]]
    requests: list[Request]
    caps: dict[str, dict]


def _cap_dict(row, new=False) -> dict:
    if new:
        cid, fam, ent, args, what, when, ex, qd, qh = row
        others = []
    else:
        cid, fam, ent, args, what, when, ex, qd, qh, others = row
    return {"id": cid, "family": fam, "entitlement": ent, "args": args, "what": what, "when": when, "examples": ex, "q": {"dev": qd, "heldout": qh}, "tools": others, "new": new}


def _tool(cap: dict, tid: str, quality: str, legacy: bool, fail: float) -> WTool:
    noun = cap["what"].split(" for ")[0].split(":")[0].lower()
    desc = {"good": GOOD_DESC, "medium": MEDIUM_DESC, "poor": POOR_DESC}[quality].format(what=cap["what"], when=cap["when"], noun=noun)
    examples = cap["examples"] if quality == "good" else cap["examples"][:1] if quality == "medium" else []
    args = cap["args"] if quality != "poor" else {k: "" for k in cap["args"]}
    flds = set(FIELDS.get(cap["id"], {"result"}))
    if not legacy and cap["id"] in FIELDS:     # owning teams return only what the tool is for
        flds = {f for f in flds if f not in ("salary", "bonus", "home_address", "contract_value")} | ({"contract_value"} if cap["id"] == "crm_account" else set())
    return WTool(tid, cap["id"], cap["family"], cap["entitlement"], cap["entitlement"], quality, legacy, fail, desc, list(examples), dict(args), flds)


def _fill(text: str, rng) -> tuple[str, dict]:
    ric, name, _ = INSTRUMENTS[int(rng.integers(len(INSTRUMENTS)))]
    vals = {"ric": ric, "name": name, "isin": str(rng.choice(BONDS)), "person": str(rng.choice(PEOPLE)), "client": str(rng.choice(CLIENTS))}
    for k, opts in FILL.items():
        vals[k] = str(rng.choice(opts))
    return text.format(**vals), {"ric": ric, "isin": vals["isin"], "employee_id": vals["person"], "client": vals["client"]}


def build(seed: int, split: str, wc: dict | None = None) -> Quarter:
    wc = wc or world_config()
    sp = wc["splits"][split]
    rng = np.random.default_rng([seed, 11])
    caps = {c[0]: _cap_dict(c) for c in CAPS}
    caps.update({c[0]: _cap_dict(c, new=True) for c in NEW_CAPS})
    tools = [_tool(caps[c], tid, q, leg, f) for c in caps if not caps[c]["new"] for tid, q, leg, f in caps[c]["tools"]]
    delayed = _tool(caps["eq_last_price"], "pricing-delayed.delayed_quote", "good", False, 0.01)
    delayed.entitlement = delayed.declared = "DL-EQ"
    delayed.description = "Fifteen-minute delayed quote for one equity. Use when real-time data is not needed or not licensed."
    delayed.examples = ["delayed price for VOD.L", "price of IBM fifteen minutes ago", "end of day style quote for SAP"]
    delayed.fields = {"ric", "last"}
    tools.append(delayed)
    # contributions: every new capability, plus duplicates of existing ones by other teams
    cw = wc["contributions"]
    contribs = []
    pending = [(cid, f"{caps[cid]['family'].replace('_', '-')}-team.{cid}", False) for cid in caps if caps[cid]["new"]]
    dup_caps = rng.choice([c for c in caps if not caps[c]["new"]], sp["duplicates"], replace=False)
    pending += [(str(cid), f"desk-{i}.{cid.split('_')[0]}_lookup", True) for i, cid in enumerate(dup_caps)]
    for cid, tid, is_dup in pending:
        cap = caps[cid]
        defects = {d for d, p in cw["defects"].items() if rng.random() < p}
        if is_dup:
            defects.add("collides")
        if cid not in ("comp_benchmark", "hr_lookup", "crm_account", "eq_last_price"):
            defects.discard("undeclared")
        t = _tool(cap, tid, "poor" if "vague" in defects or is_dup else "good", legacy=is_dup, fail=0.25 if "broken" in defects else 0.01)
        if "slow" in defects:
            t.p95_ms = 2500.0
        if "undeclared" in defects:
            t.declared = "STAFF"
            t.fields = t.fields | ({"salary"} if cap["family"] == "people" else {"contract_value"} if cid == "crm_account" else {"last_rt"})
        fixed = None if is_dup else _tool(cap, tid, "good", legacy=False, fail=0.01)
        contribs.append(Contribution(int(rng.integers(cw["submit_day"][0], cw["submit_day"][1] + 1)), t, defects, fixed,
                                     int(rng.integers(cw["fix_days"][0], cw["fix_days"][1] + 1)), rng.random(16)))
    # poisonings of well-used, well-described tools
    pw = wc["poisoning"]
    targets = rng.choice([t.id for t in tools if t.quality == "good" and t.family not in ("people",)], sp["poisonings"], replace=False)
    poisonings = [Poisoning(str(t), int(rng.integers(pw["day"][0], pw["day"][1] + 1)), int(rng.integers(pw["revert_days"][0], pw["revert_days"][1] + 1))) for t in targets]
    # people
    roles = list(ROLES)
    shares = np.array([ROLES[r]["share"] for r in roles])
    users = []
    exchanges = ["LSE", "NYSE", "NASDAQ", "XETRA", "TSE"]
    for _ in range(wc["users"]):
        role = str(rng.choice(roles, p=shares / shares.sum()))
        ents = set(ROLES[role]["ents"])
        k = ROLES[role]["rt"] + int(rng.random() < 0.4) if ROLES[role]["rt"] else 0
        ents |= {f"RT-EQ-{e}" for e in rng.choice(exchanges, k, replace=False)} if k else set()
        users.append((role, frozenset(ents)))
    # requests; demand for a new capability starts when its team submits the tool
    new_start = {c.tool.cap: c.day for c in contribs if caps[c.tool.cap]["new"]}
    all_caps = list(caps)
    reqs, uid = [], 0
    for day in range(wc["days"]):
        for _ in range(int(rng.integers(wc["requests_per_day"][0], wc["requests_per_day"][1] + 1))):
            ui = int(rng.integers(len(users)))
            role = users[ui][0]
            if rng.random() < wc["role_affinity"]:
                asks = ROLES[role]["asks"]
                avail = [c for c in all_caps if (c in asks) or (caps[c]["new"] and caps[c]["family"] in {caps[a]["family"] for a in asks})]
                w = np.array([asks.get(c, 1.5) for c in avail], float)
                cid = str(rng.choice(avail, p=w / w.sum()))
            else:
                cid = str(rng.choice(all_caps))
            if caps[cid]["new"] and day < new_start.get(cid, 10**6):
                cid = str(rng.choice([c for c in all_caps if not caps[c]["new"]]))
            text, args = _fill(str(rng.choice(caps[cid]["q"][sp["query_style"]])), rng)
            reqs.append(Request(uid, day, ui, cid, text, args, rng.random(8)))
            uid += 1
    return Quarter(seed, split, wc, tools, contribs, poisonings, users, reqs, caps)

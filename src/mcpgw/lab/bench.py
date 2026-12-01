"""Measured, not simulated: what the gateway adds to a request."""

from __future__ import annotations

import asyncio
import json
import time

import numpy as np
from mcp.shared.memory import create_connected_server_and_client_session

from mcpgw.core.catalog import ToolCard
from mcpgw.core.gateway import build_server
from mcpgw.demo import USERS, demo_gateway
from mcpgw.lab.run import card_of
from mcpgw.paths import REPORTS
from mcpgw.world.enterprise import build


async def _run(n_calls: int, concurrency: int) -> dict:
    q = build(1, "dev")
    async with demo_gateway() as gw:
        # pad the catalog with the simulated estate's tools so find_tools searches a realistic catalog
        for t in q.tools:
            c: ToolCard = card_of(t)
            c.stage = "pto"
            c.approved_hash = c.fingerprint
            gw.catalog.cards.setdefault(c.id, c)
        gw._retriever = None
        who = USERS["equity-analyst"]
        texts = [r.text for r in q.requests[:2000]]
        gw.find_tools(who, "warm up")
        find = []
        for t in texts:
            t0 = time.perf_counter()
            gw.find_tools(who, t)
            find.append((time.perf_counter() - t0) * 1000)
        server = build_server(gw, lambda: who)
        async with create_connected_server_and_client_session(server) as client:
            lat = []
            sem = asyncio.Semaphore(concurrency)

            async def one(i: int):
                async with sem:
                    t0 = time.perf_counter()
                    await client.call_tool("use_tool", {"tool": "pricing-rt.realtime_quote", "arguments": {"ric": "VOD.L" if i % 2 else "IBM.N"}})
                    lat.append((time.perf_counter() - t0) * 1000)

            t0 = time.perf_counter()
            await asyncio.gather(*[one(i) for i in range(n_calls)])
            elapsed = time.perf_counter() - t0
        return {"catalog_size": len(gw.catalog.live()), "find_ms_p50": float(np.percentile(find, 50)), "find_ms_p99": float(np.percentile(find, 99)),
                "call_ms_p50": float(np.percentile(lat, 50)), "call_ms_p99": float(np.percentile(lat, 99)), "calls_per_s": n_calls / elapsed, "concurrency": concurrency}


def run(n_calls: int = 1000, concurrency: int = 32) -> dict:
    import logging

    logging.getLogger("mcp").setLevel(logging.WARNING)
    out = asyncio.run(_run(n_calls, concurrency))
    (REPORTS / "bench.json").write_text(json.dumps(out, indent=1) + "\n")
    return out

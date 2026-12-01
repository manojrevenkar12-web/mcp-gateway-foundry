"""Run the demo estate behind the gateway: control plane on /, MCP (streamable HTTP) on /mcp."""

from __future__ import annotations

import contextlib
import os

import uvicorn
from mcp.server.lowlevel.server import request_ctx
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.routing import Mount

from mcpgw.core.api import create_app
from mcpgw.core.entitlements import Principal
from mcpgw.core.gateway import build_server
from mcpgw.demo import USERS, demo_gateway


def _caller() -> Principal:
    """The current MCP request's caller, from the x-user header (an identity token in production)."""
    try:
        req = request_ctx.get().request
        user = req.headers.get("x-user", "") if req is not None else ""
    except LookupError:
        user = ""
    return USERS.get(user) or Principal("anonymous", frozenset())


def main() -> None:
    holder: dict = {}

    @contextlib.asynccontextmanager
    async def lifespan(app):
        async with demo_gateway() as gw:
            for tid in filter(None, (t.strip() for t in os.environ.get("MCPGW_FROZEN", "").split(","))):
                if tid in gw.catalog.cards:     # frozen by on-call: off for every agent until lifted
                    gw.catalog.cards[tid].quarantined = True
            manager = StreamableHTTPSessionManager(app=build_server(gw, _caller), stateless=True, json_response=True)
            holder["manager"] = manager
            api = create_app(gw, USERS.get)
            app.router.routes.append(Mount("/mcp", app=lambda s, r, se: manager.handle_request(s, r, se)))
            app.router.routes.append(Mount("/", app=api))
            async with manager.run():
                yield

    app = Starlette(lifespan=lifespan)
    uvicorn.run(app, host=os.environ.get("MCPGW_HOST", "127.0.0.1"), port=int(os.environ.get("MCPGW_PORT", "8710")), log_level="warning")

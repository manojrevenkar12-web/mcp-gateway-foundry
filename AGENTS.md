# AGENTS.md

mcp-gateway-foundry is an internal MCP gateway: it federates teams' MCP servers behind one endpoint, retrieves the few
tools a request needs, checks entitlements at tool, argument and field level, wraps legacy systems, pins approved tool
descriptions, runs Skills through the same checks, and promotes contributed tools through automated gates. A simulated
enterprise with hidden truth scores it against direct connections and an allowlist proxy.

## Layout

| Path | What it is | May import |
|---|---|---|
| `src/mcpgw/core/` | The gateway: catalog, entitlements, retrieval, promotion, wrapper, skills, audit, gateway, api. | `mcpgw.core`, `mcpgw.paths` |
| `src/mcpgw/demo.py`, `serve.py` | A small real estate behind the gateway (three MCP servers, one legacy HR system). | `mcpgw.core`, `mcpgw.paths` |
| `src/mcpgw/world/` | The simulated enterprise: estate, quarter generator, model behaviour. | `mcpgw.paths` |
| `src/mcpgw/lab/` | Designs, runner, experiments, reports, snapshot, bench, held-out lock. | everything |
| `config/gateway.yaml` | Everything the gateway knows. | |
| `config/world.yaml` | The simulation's truth. Read only by `world/` and `lab/`. | |
| `templates/` | Tool contribution template, Skill examples. | |
| `ui/` | React + TypeScript + Vite + Framer Motion dashboard over `reports/`. | |
| `reports/` | Generated. Never edit by hand. | |

## Invariants

1. `mcpgw.core` never imports `mcpgw.world` or `mcpgw.lab` and never reads `world.yaml` (`tests/test_boundaries.py`).
2. The model never decides access. Every call goes through `McpGateway.call`: tool, argument and field checks, then audit.
3. A downgrade never falls back to the licensed tool; if the delayed product is unavailable, the call is refused.
4. A tool reaches agents only at stage `pto` with its approved fingerprint; any change to description, examples or argument docs quarantines it.
5. Skills call tools through the gateway's call path, never upstreams directly.
6. Every design runs on the same quarter; a design is the gateway with parts switched off.
7. Held-out runs once (`mcpgw heldout`); `reports/heldout.lock` freezes the report and decision code; CI checks it with the standard library only.
8. README numbers come from `mcpgw report`. Never type a result into the README.

## Commands

```bash
pip install -e ".[dev]"
pytest -q                     # about 20 s
ruff check src tests
mcpgw serve                   # 127.0.0.1:8710, MCP at /mcp
mcpgw check-tool templates/tool.yaml
mcpgw dev                     # about 70 s on 2 cores
mcpgw snapshot && mcpgw bench && mcpgw report
mcpgw lock
cd ui && npm ci && npm test && npm run build
```

## Conventions

- Python 3.11+, ruff line length 180, type hints on public functions.
- A new entitlement rule: `config/gateway.yaml` first, then `core/entitlements.py`, then a test in `tests/test_catalog_entitlements.py`.
- A new promotion check: `core/promotion.py`, wired into `evaluate`, with a passing and a failing case in `tests/test_retrieval_promotion.py`.
- UI: tokens in `ui/src/theme/`, one folder per feature, loading, error and empty states, motion respects reduced motion.

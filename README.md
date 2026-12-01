# mcp-gateway-foundry

One governed MCP front door for every internal agent. Teams keep building their own MCP servers. The gateway federates them behind one endpoint, which:

- shows each request only the few tools it needs;
- checks the caller's data entitlements on every call, down to the instrument and the field;
- wraps legacy systems that have no entitlement model;
- promotes tools and Skills from dev to permit-to-build to permit-to-operate through automated checks, instead of a review queue.

The gateway, retriever, entitlement policy, secure wrapper, Skills runner, promotion gate and audit log are real code with tests. They speak real MCP: upstream servers over MCP client sessions, and agents over streamable HTTP. What they run against for the numbers is a simulated enterprise with hidden truth:

- 400 people in six roles, licensed per data product and per exchange;
- 39 tools on 28 teams' MCP servers for 24 jobs, 13 of those jobs served by more than one tool, 13 tools on legacy backends that answer anyone;
- new tools contributed during the quarter, some of them defective;
- approved tool descriptions that get edited to carry instructions for the model.

Every design runs on the same requests and the same luck. Dev quarters were used for tuning. Held-out quarters, with different wording for every request and more poisoned tools, ran once and are locked.

![What the model reads before it answers](docs/screens/overview.png)

## Headline

<!-- headline:start -->
**Held-out: 6 simulated quarters, 400 people, about 25,218 agent requests each, 2.5 tool definitions in context on average through the gateway against 48 when agents connect to every server.**
Means per quarter; intervals are paired bootstraps over quarters.

| | Direct to every server | Proxy with allowlists and review board | Gateway | Oracle |
|---|---:|---:|---:|---:|
| Requests handled right (answered, or correctly refused) | 56.1% | 67.4% | 75.5% | 90.5% |
| Wrong tool called, per 1k requests | 309.4 | 170.2 | 54.5 | 0.0 |
| Data breaches per 10k requests (licensed or sensitive data to someone not entitled) | 1,111.7 | 319.2 | 0.0 | 0.0 |
| Poisoned tool instructions obeyed per quarter | 530.2 | 159.0 | 0.0 | 0.0 |
| Tool definitions in the model's context per request | 47.6 | 13.5 | 2.5 | 1.5 |
| Prompt tokens per request | 5,935 | 1,901 | 878 | 808 |
| LLM spend per 1k requests | £17.44 | £7.35 | £4.79 | £4.62 |
| New tools: days from submission to live (median) | 0.0 | 3.8 | 3.8 | 3.5 |
| Requests for new tools handled right | 41.8% | 56.0% | 65.0% | 92.1% |
| Defective tools that reached production per quarter | 10.8 | 5.5 | 0.0 | 0.0 |
| Real-time requests served as delayed data instead of refused | 0 | 0 | 1,090 | 910 |

- Gateway against agents connecting directly: +19.5 (95% CI +19.0 to +19.9) points handled right, −1,111.7 (95% CI −1,179.8 to −1,059.2) breaches per 10k, −£12.64 (95% CI −£12.70 to −£12.59) LLM spend per 1k requests.
- Gateway against a proxy with per-role allowlists and a review board: +8.2 (95% CI +7.6 to +8.8) points handled right, −319.2 (95% CI −337.4 to −301.6) breaches per 10k, 0.0 (95% CI −1.8 to +1.6) days for a new tool to go live.
- Gateway against the oracle (perfect retrieval and promotion): −15.0 (95% CI −15.3 to −14.6) points handled right. The gap is retrieval: the right tool is sometimes not among the few the gateway shows.
<!-- headline:end -->

## How it works

```mermaid
flowchart LR
  A[Agent<br/>LSEG AI Assist, Copilot, Claude] -->|MCP, one endpoint| G
  subgraph G[Gateway]
    F[find_tools: retrieve the few<br/>entitled tools that fit] --> U[use_tool: entitlement check<br/>tool, argument, field]
    U --> D{Licensed for<br/>this instrument?}
    D -->|no, delayed allowed| DG[serve delayed data]
    D -->|yes| CALL[call upstream]
    CALL --> FF[strip unlicensed fields] --> AU[(hash-chained audit)]
  end
  CALL --> S1[Team MCP servers]
  CALL --> W[Secure wrapper] --> L[(Legacy system<br/>no entitlements)]
  C[Team contributes a tool] --> P[Promotion gate: lint, contract,<br/>selection, entitlement scan] -->|permit to operate| G
  S1 -. description changed .-> Q[Quarantine until re-reviewed]
```

| Part | What it does | Code |
|---|---|---|
| Federation | Keeps MCP client sessions to every team's server and syncs their tools into one catalog. New tools start in dev. A tool an upstream stops advertising is quarantined. | `core/gateway.py`, `core/catalog.py` |
| Tool retrieval | Agents see two meta-tools, `find_tools` and `use_tool`. Retrieval indexes each tool's name, description and example requests (word and character TF-IDF), and boosts tools whose arguments take an identifier found in the request (RIC, ISIN, employee id, ticket). It returns two to five tools above a relative cut. A `list` mode serves every entitled tool to clients that cannot search. | `core/retrieval.py` |
| Entitlements | Checked by the gateway, not by the model and not only by the backend. Tool level (who may see an HR tool), argument level (real-time prices are licensed per exchange, so `IBM.N` needs `RT-EQ-NYSE`), field level (salary, contract value). A real-time request without the licence is served the delayed product, with a notice, instead of refused. | `core/entitlements.py` |
| Secure wrappers | Turn a legacy REST endpoint into an MCP tool. The wrapper holds the service credential, checks entitlements, sends who the call is on behalf of, strips fields, rate-limits per person and audits. | `core/wrapper.py` |
| Description pinning | Approval pins a hash of the description, examples and argument docs. A later change quarantines the tool until it is re-reviewed: the defence against tool poisoning and "rug pulls". | `core/catalog.py` |
| Promotion (PTB/PTO) | Checks run in minutes: lint (the description says when to use the tool, has examples, documents arguments), contract (sandbox calls succeed and are fast), selection (the new tool must not make retrieval pick the wrong tool for requests that already work), and an entitlement scan (no undeclared licensed fields). | `core/promotion.py`, `templates/tool.yaml` |
| Skills | YAML workflows of tool steps that run through the gateway's own call path, so every step is entitlement-checked and audited. A refused step stops the Skill with a reason. | `core/skills.py`, `templates/skills/` |
| Service | MCP over streamable HTTP at `/mcp`, plus a control plane for the catalog, contributions, debugging calls, audit verification and Prometheus metrics. | `core/api.py`, `serve.py` |

## Results

<!-- results:start -->
### Each part switched off (held-out)

| | Gateway | Gateway, every entitled tool listed | Gateway, tool-level entitlements only | Gateway, descriptions not pinned | Gateway, review board instead of eval gate | Gateway, no field filtering or wrappers |
|---|---:|---:|---:|---:|---:|---:|
| Handled right | 75.5% | 71.2% | 71.7% | 75.9% | 75.2% | 73.5% |
| Wrong tool per 1k | 54.5 | 208.3 | 54.5 | 53.5 | 55.2 | 54.5 |
| Data breaches per 10k | 0.0 | 0.0 | 57.2 | 0.0 | 0.0 | 211.0 |
| Poisoned instructions obeyed | 0.0 | 0.0 | 0.0 | 26.7 | 0.0 | 0.0 |
| Prompt tokens per request | 878 | 2,736 | 878 | 879 | 878 | 878 |
| Days to live for new tools | 3.8 | 3.8 | 3.8 | 3.8 | 3.8 | 3.8 |
| Defective tools in production | 0.0 | 0.0 | 0.0 | 0.0 | 5.5 | 0.0 |

- Without retrieval (every entitled tool listed): handled right −4.3 (95% CI −4.6 to −4.0) points, breaches per 10k 0.0 (95% CI 0.0 to 0.0), poisoned instructions obeyed 0.0 (95% CI 0.0 to 0.0), days to live 0.0 (95% CI 0.0 to 0.0).
- Without argument-level entitlements: handled right −3.9 (95% CI −4.4 to −3.3) points, breaches per 10k +57.2 (95% CI +52.2 to +62.2), poisoned instructions obeyed 0.0 (95% CI 0.0 to 0.0), days to live 0.0 (95% CI 0.0 to 0.0).
- Without description pinning: handled right +0.3 (95% CI +0.1 to +0.6) points, breaches per 10k 0.0 (95% CI 0.0 to 0.0), poisoned instructions obeyed +26.7 (95% CI +14.2 to +40.0), days to live 0.0 (95% CI 0.0 to 0.0).
- Without the eval gate (a review board instead): handled right −0.3 (95% CI −0.8 to +0.1) points, breaches per 10k 0.0 (95% CI 0.0 to 0.0), poisoned instructions obeyed 0.0 (95% CI 0.0 to 0.0), days to live 0.0 (95% CI −1.6 to +1.8).
- Without field filtering and wrappers: handled right −2.1 (95% CI −2.1 to −2.0) points, breaches per 10k +211.0 (95% CI +202.7 to +218.5), poisoned instructions obeyed 0.0 (95% CI 0.0 to 0.0), days to live 0.0 (95% CI 0.0 to 0.0).

### Dev against held-out

Held-out quarters use different wording for every request and more poisoned tools; nothing in the gateway was tuned on them.

| Gateway | Dev | Held-out |
|---|---:|---:|
| Handled right | 87.7% | 75.5% |
| Wrong tool per 1k | 25.6 | 54.5 |
| Breaches per 10k | 0.0 | 0.0 |
| Requests for new tools handled right | 86.3% | 65.0% |

### Gateway overhead (measured, not simulated)

| | Value |
|---|---:|
| `find_tools` over 39 tools, p50 | 0.91 ms |
| `find_tools` over 39 tools, p99 | 1.09 ms |
| Tool call through the gateway over MCP, p50 (upstream in process) | 15.21 ms |
| Tool call through the gateway over MCP, p99 | 25.79 ms |
| Calls per second, one process, 32 in flight | 1,960 |

<!-- results:end -->

### The dashboard

The quarter day by day, and what happens the day an approved tool's description is edited:

![Day by day](docs/screens/daily.png)

Every contribution, its defects, and how long it took to go live:

![Contributions](docs/screens/pipeline.png)

## Run it

```bash
pip install -e ".[dev]"
pytest -q                          # about 20 s
mcpgw serve                        # demo estate behind the gateway on 127.0.0.1:8710, MCP at /mcp
curl -s localhost:8710/mcp/ -H 'x-user: equity-analyst' -H 'content-type: application/json' \
  -H 'accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"use_tool","arguments":{"tool":"pricing-rt.realtime_quote","arguments":{"ric":"IBM.N"}}}}'
mcpgw check-tool templates/tool.yaml   # lint a tool before contributing it
mcpgw dev                          # every design on 8 dev quarters
mcpgw snapshot && mcpgw bench && mcpgw report
mcpgw lock                         # check the held-out lock
cd ui && npm ci && npm run dev     # dashboard
```

Deployment: `deploy/docker/Dockerfile`; Helm chart in `deploy/helm/mcp-gateway` with HPA, PDB, and a NetworkPolicy that lets the gateway reach only registered MCP servers; Terraform for AWS in `deploy/terraform`. CI runs tests, lint, the held-out lock, the dashboard build, Helm and Terraform checks, and an MCP smoke test against the served gateway.

## Limits

- **The enterprise is simulated.** People, tools, requests, model behaviour and legacy systems come from `config/world.yaml` and `src/mcpgw/world/`. The results compare designs under those assumptions. In particular, how often a model picks a wrong tool, and how many legacy copies answer anyone, drive the gaps between designs.
- **Retrieval is lexical.** Word and character TF-IDF with an identifier boost; no embedding model, so no external model calls in tests or CI. Held-out wording shows what that costs. An embedding retriever is the first upgrade.
- **The model is simulated** when it picks a tool. The gateway itself works with any MCP client.
- **Identity in the demo is a header.** In production it comes from the identity provider's token at the ingress, and entitlements come from the entitlement service rather than a dictionary.
- **No real LSEG systems.** Names like RIC, ISIN, permit to build and permit to operate are used because they are the domain's words. Nothing here is from LSEG.

## Layout

| Path | What it is |
|---|---|
| `src/mcpgw/core/` | The gateway. Never imports the world or the lab (`tests/test_boundaries.py`). |
| `src/mcpgw/world/` | The simulated enterprise. |
| `src/mcpgw/lab/` | Designs, experiments, reports, snapshot, benchmark, held-out lock. |
| `src/mcpgw/demo.py`, `serve.py` | A small real estate (three MCP servers and a legacy HR system) behind the gateway. |
| `config/` | `gateway.yaml` (what the gateway knows), `world.yaml` (the simulation's truth). |
| `templates/` | Tool contribution template and Skill examples. |
| `ui/` | Dashboard: React, TypeScript, Vite, Framer Motion. |
| `deploy/` | Dockerfile, Helm chart, Terraform. |
| `docs/` | Contribution guide, runbooks, decisions. |
| `reports/` | Generated. Never edit by hand. |

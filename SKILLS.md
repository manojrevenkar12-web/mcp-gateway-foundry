# SKILLS.md

## Contribute a tool (for product teams)
1. Copy `templates/tool.yaml`; write a description that says what the tool does and when to use it, three example requests, and every argument.
2. `mcpgw check-tool your_tool.yaml` until it passes lint.
3. Register your MCP server with the gateway; the tool appears in `dev`.
4. Submit to `POST /contributions` with sandbox call results and sample output fields; the gate answers in minutes with the checks it ran.

## Write a Skill
1. Copy `templates/skills/bond_risk.yaml`; steps reference inputs as `{name}` and earlier results as `{step.field}`.
2. Use only live tools; every step is entitlement-checked as the person running the Skill.

## Respond to a quarantined tool
1. `GET /catalog` shows it with `quarantined: true`; the audit log has the sync event.
2. Diff the description against the approved one; if the change is legitimate, re-run the promotion gate; if not, page security (docs/runbooks.md).

## Re-run the study
`mcpgw dev`, then `mcpgw snapshot && mcpgw bench && mcpgw report`. Held-out is never re-run.

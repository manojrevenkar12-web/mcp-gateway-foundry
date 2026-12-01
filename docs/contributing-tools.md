# Contributing a tool to the gateway

The gateway serves your tool to every agent in the company, but only the requests that need it will see it. What
decides that is your description and examples, so they are part of your code.

## What good looks like

- **Description**: one sentence on what the tool returns, one on when to use it ("Use when someone asks…").
- **Examples**: three or more requests in the words people use. They train retrieval and become golden queries that
  protect your tool from later contributions that would steal its traffic.
- **Arguments**: every argument documented, with an example value.
- **Entitlement**: the licence your data needs. If your output includes a licensed field (real-time prices, salary,
  contract value), declare it; the gate scans sample outputs and will reject undeclared fields.

## What the gate checks

| Check | Fails when |
|---|---|
| Lint | the description is short, does not say when to use the tool, has fewer than 3 examples, or an argument is undocumented |
| Contract | more than 5% of 40 sandbox calls fail, or p95 latency is over 1.5 s |
| Selection | adding your tool lowers top-1 retrieval on existing tools' example requests by more than 2 points |
| Entitlements | sample outputs contain fields that need a licence you did not declare |

A rejection lists what failed. Fix and resubmit; there is no queue.

## If your tool duplicates one that exists

The selection check will usually catch it. Talk to the owning team: extend their tool or contribute yours as a
replacement with a migration plan. Two tools for one job make agents worse at both.

## After approval

The description, examples and argument docs are pinned. Changing them quarantines the tool until it passes the gate
again. That is deliberate: a description is an instruction to every model that reads it.

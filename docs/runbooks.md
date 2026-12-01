# Runbooks

## A tool was quarantined
- **Signal.** `mcpgw_quarantined_total` rises; the catalog shows the tool with `quarantined: true`.
- **First.** Diff the upstream description against the approved fingerprint. Look for instructions to the model, URLs, requests to call other tools.
- **If malicious or unexplained.** Page security. Keep the tool quarantined, and check the audit log for calls made with the changed description (there should be none).
- **If legitimate.** The owning team resubmits through the gate.

## Entitlement denials spike
- **Signal.** `mcpgw_denied_total` rises.
- **First.** Group audit entries by `needs`. A new licence code usually means a tool declared an entitlement the directory does not know yet.
- **Never.** Widen an entitlement to make denials go away; fix the mapping with the data licensing team.

## Downgrades stop
- **Signal.** `mcpgw_downgraded_total` flat while real-time traffic continues.
- **Likely.** The delayed product is quarantined or down. Requests are being refused rather than served real-time data, by design. Restore the delayed tool.

## An upstream server is failing
- **Signal.** `mcpgw_upstream_errors_total`.
- **First.** The gateway answers with an error per call; agents see a refusal, not a hang. Page the owning team listed in the catalog.

## Suspected data leak through a tool
- Freeze the tool (quarantine it in the catalog), page security and data protection, pull audit entries by tool and time.
  The audit chain must verify (`GET /audit/verify`) before it is used as evidence.

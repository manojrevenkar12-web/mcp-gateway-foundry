# 1. Federate teams' MCP servers instead of rebuilding tools centrally

**Context.** The central team cannot build every tool, and product teams know their systems.

**Decision.** Teams own their MCP servers. The gateway federates them, holds the catalog, enforces entitlements and decides what is live. The central team builds tools "for" teams only where no team can yet, and moves them to the owning team with the contribution template.

**Consequences.** Duplicates appear; the selection check and retrieval are how the gateway copes. Upstream changes must be synced and pinned.

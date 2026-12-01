# 3. Check entitlements at the gateway, at three levels

**Context.** Backends differ: some enforce licences, legacy ones answer anyone with a service key. A model must never be the thing that decides access.

**Decision.** The gateway checks every call: tool level, argument level (real-time data per exchange), field level (salary, contract value). When a real-time licence is missing but delayed data is licensed, it serves the delayed product with a notice. If the delayed product is unavailable, it refuses; it never falls back to the licensed tool.

**Consequences.** Licences live in config and the entitlement service, not in prompts. The fallback rule came from a bug the simulation found: a quarantined delayed tool made the first version fall back to real-time data.

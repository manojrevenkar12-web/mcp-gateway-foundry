# 5. An automated promotion gate instead of a review board

**Context.** A review board is slow when busy and catches about half of defects in our assumptions. Most defects are mechanical: vague descriptions, flaky backends, duplicates, undeclared licensed fields.

**Decision.** Permit to build and permit to operate are granted by checks a reviewer can read: lint, contract calls, a selection check against existing golden queries, and an entitlement scan of sample outputs. People review what the checks cannot judge: new data classes, new entitlements, new legacy wrappers.

**Consequences.** No defective tools reached production in any simulated quarter. Time to live was about the same as a review board's on held-out quarters, because rejected tools wait for their teams' fixes.

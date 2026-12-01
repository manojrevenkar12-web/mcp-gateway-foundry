# 4. Pin approved tool descriptions

**Context.** A tool description is an instruction to every model that reads it. An approved tool can be edited upstream to carry hidden instructions ("tool poisoning", "rug pull").

**Decision.** Approval stores a fingerprint of description, examples and argument docs. Any change quarantines the tool until it passes the gate again.

**Consequences.** Legitimate description improvements need a resubmission. Retrieval alone already limits exposure (a poisoned tool is only seen by requests that need it); pinning removes it.

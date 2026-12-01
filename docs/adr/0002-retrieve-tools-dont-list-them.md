# 2. Retrieve tools per request instead of listing them all

**Context.** Every tool definition in context costs tokens on every turn and is another wrong option. With dozens of teams contributing, listing every entitled tool cost 16 points of correct handling in dev quarters (README).

**Decision.** Agents see `find_tools` and `use_tool`. Retrieval is lexical (word and character TF-IDF over name, description and examples) plus an identifier boost. A `list` mode remains for clients that cannot search.

**Consequences.** Retrieval quality now bounds correctness: on held-out wording the gateway is well short of the oracle. The next step is an embedding retriever evaluated on the same golden sets, and feeding missed requests back into contributors' examples.

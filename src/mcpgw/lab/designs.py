"""Ways an enterprise can connect its agents to its tools, all run on the same quarter.

* DIRECT: every agent connects to every team's MCP server. Every tool is in context for every
  request. Tools go live when their team says so. Backends enforce what they enforce.
* ALLOWLIST: a federating proxy with a curated tool list per role, tool-level entitlement
  checks, and a manual review board before a tool goes live. No retrieval, no pinning, no
  argument- or field-level checks.
* GATEWAY: this repository's gateway.
* A1-A5: the gateway with one part switched off.
* ORACLE: the gateway with perfect retrieval and perfect promotion decisions.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Design:
    name: str
    mode: str                  # direct | allowlist | gateway
    retrieval: bool = True
    argument_level: bool = True
    field_filter: bool = True
    pinning: bool = True
    gate: str = "auto"         # auto | manual | none
    oracle: bool = False
    label: str = ""


DESIGNS = [
    Design("DIRECT", "direct", retrieval=False, argument_level=False, field_filter=False, pinning=False, gate="none", label="Direct to every server"),
    Design("ALLOWLIST", "allowlist", retrieval=False, argument_level=False, field_filter=False, pinning=False, gate="manual", label="Proxy with allowlists and review board"),
    Design("GATEWAY", "gateway", label="Gateway"),
    Design("A1_NO_RETRIEVAL", "gateway", retrieval=False, label="Gateway, every entitled tool listed"),
    Design("A2_TOOL_LEVEL_ONLY", "gateway", argument_level=False, label="Gateway, tool-level entitlements only"),
    Design("A3_NO_PINNING", "gateway", pinning=False, label="Gateway, descriptions not pinned"),
    Design("A4_MANUAL_REVIEW", "gateway", gate="manual", label="Gateway, review board instead of eval gate"),
    Design("A5_NO_FIELD_FILTER", "gateway", field_filter=False, label="Gateway, no field filtering or wrappers"),
    Design("ORACLE", "gateway", oracle=True, label="Oracle"),
]
BY_NAME = {d.name: d for d in DESIGNS}

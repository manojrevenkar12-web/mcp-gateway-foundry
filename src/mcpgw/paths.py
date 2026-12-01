from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(os.environ.get("MCPGW_CONFIG", ROOT / "config"))
REPORTS = Path(os.environ.get("MCPGW_REPORTS", ROOT / "reports"))
TEMPLATES = Path(os.environ.get("MCPGW_TEMPLATES", ROOT / "templates"))


def gateway_config() -> dict:
    import yaml

    return yaml.safe_load((CONFIG / "gateway.yaml").read_text())

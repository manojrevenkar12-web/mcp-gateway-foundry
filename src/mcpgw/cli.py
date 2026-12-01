"""mcpgw: run the lab, write reports, serve the gateway, check a tool before contributing it."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mcpgw")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dev", help="every design on the dev quarters; writes reports/dev.json and the README")
    sub.add_parser("heldout", help="run the held-out quarters once, then lock")
    sub.add_parser("report", help="rewrite README sections from reports/*.json")
    sub.add_parser("lock", help="check the held-out lock")
    sub.add_parser("snapshot", help="trace one dev quarter for the dashboard")
    sub.add_parser("bench", help="measure gateway overhead")
    sub.add_parser("serve", help="run the demo estate behind the gateway on 127.0.0.1:8710 (MCP at /mcp)")
    c = sub.add_parser("check-tool", help="lint a tool contribution (YAML) before submitting it")
    c.add_argument("path")
    a = ap.parse_args(argv)

    if a.cmd in ("dev", "heldout"):
        from mcpgw.lab import lock
        from mcpgw.lab.experiments import run_split
        from mcpgw.lab.report import write_readme
        from mcpgw.paths import REPORTS

        if a.cmd == "heldout" and (REPORTS / "heldout.json").exists():
            print("held-out already ran; reports/heldout.json is locked.", file=sys.stderr)
            return 1
        r = run_split(a.cmd)
        (REPORTS / f"{a.cmd}.json").write_text(json.dumps(r, indent=1, sort_keys=True) + "\n")
        if a.cmd == "heldout":
            lock.write()
        write_readme()
        return 0
    if a.cmd == "report":
        from mcpgw.lab.report import write_readme

        write_readme()
        return 0
    if a.cmd == "lock":
        from mcpgw.lab import lock

        ok, bad = lock.check()
        print("held-out lock verified" if ok else f"held-out lock MISMATCH: {bad}")
        return 0 if ok else 1
    if a.cmd == "snapshot":
        from mcpgw.lab import snapshot

        snapshot.write()
        return 0
    if a.cmd == "bench":
        from mcpgw.lab import bench

        print(json.dumps(bench.run(), indent=1))
        return 0
    if a.cmd == "serve":
        from mcpgw.serve import main as serve

        serve()
        return 0
    if a.cmd == "check-tool":
        import yaml

        from mcpgw.core.catalog import ToolCard
        from mcpgw.core.promotion import lint
        from mcpgw.paths import gateway_config

        d = yaml.safe_load(Path(a.path).read_text())
        res = lint(ToolCard(d["id"], d["description"], d.get("examples", []), d.get("args", {}), d.get("entitlement", "STAFF"), owner=d.get("owner", "")), gateway_config())
        print(("ok: " if res.ok else "fix before submitting: ") + res.detail)
        return 0 if res.ok else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

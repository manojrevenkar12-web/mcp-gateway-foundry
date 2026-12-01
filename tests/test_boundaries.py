import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "src" / "mcpgw" / "core"


def test_core_never_imports_world_or_lab():
    for f in CORE.glob("*.py"):
        tree = ast.parse(f.read_text())
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for n in names:
                assert not n.startswith(("mcpgw.world", "mcpgw.lab")), f"{f.name} imports {n}"


def test_core_never_reads_world_config():
    for f in CORE.glob("*.py"):
        tree = ast.parse(f.read_text())
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, ast.Module | ast.FunctionDef | ast.ClassDef | ast.AsyncFunctionDef)
                and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                assert "world" not in node.value, f"{f.name}: {node.value!r}"

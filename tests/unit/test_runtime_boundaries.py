"""Live loads this directory by itself, without the server or its dependencies."""

import ast
import sys
from pathlib import Path

REMOTE = Path(__file__).resolve().parents[2] / "AbletonMCP_Remote_Script"
HOST_MODULES = {"Live", "_Framework", "ableton"}


class RuntimeImports(ast.NodeVisitor):
    def __init__(self) -> None:
        self.roots: set[str] = set()

    def visit_If(self, node: ast.If) -> None:
        # Include the runtime fallback for TYPE_CHECKING-only declarations.
        if isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING":
            for statement in node.orelse:
                self.visit(statement)
        else:
            self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        self.roots.update(alias.name.partition(".")[0] for alias in node.names)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level == 0 and node.module:
            self.roots.add(node.module.partition(".")[0])


def test_remote_runtime_imports_need_only_python_and_live() -> None:
    for path in sorted(REMOTE.rglob("*.py")):
        imports = RuntimeImports()
        imports.visit(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        unexpected = imports.roots - sys.stdlib_module_names - HOST_MODULES
        assert not unexpected, f"{path.relative_to(REMOTE)} imports {sorted(unexpected)}"

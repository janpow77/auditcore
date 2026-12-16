import ast
import sys
from pathlib import Path


def test_only_standard_library_and_local_imports() -> None:
    for path in (Path(__file__).parents[1] / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                assert all(
                    item.name.split(".")[0] in sys.stdlib_module_names for item in node.names
                )
            if isinstance(node, ast.ImportFrom) and not node.level:
                assert node.module and node.module.split(".")[0] in sys.stdlib_module_names

"""Regression: Dify's loader requires exactly one Tool subclass per tool module,
counting every name in the module namespace (imported names included)."""
import importlib
import inspect
from pathlib import Path

import pytest
from dify_plugin import Tool

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
MODULES = sorted(p.stem for p in TOOLS_DIR.glob("replynodes_*.py"))


def test_modules_found():
    assert len(MODULES) == 5


@pytest.mark.parametrize("name", MODULES)
def test_exactly_one_tool_subclass(name):
    module = importlib.import_module(f"tools.{name}")
    subclasses = [
        obj
        for obj in vars(module).values()
        if inspect.isclass(obj) and issubclass(obj, Tool) and obj is not Tool
    ]
    assert len(subclasses) == 1, [c.__name__ for c in subclasses]

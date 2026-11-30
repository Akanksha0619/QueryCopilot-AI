import importlib
import types

import pytest

from app.workers.python.validator import ALLOWED_IMPORTS, BANNED_ATTRS, BANNED_BUILTIN_ATTRS, validate_python


@pytest.mark.parametrize("code", [
    "eval('1')", "exec('x=1')", "f = eval\nf('1')", "compile('1','a','eval')",
    "import os\nos.system('ls')", "import subprocess", "from os import path", "import socket",
    "import requests", "open('/etc/passwd').read()", "__import__('os')",
    "().__class__.__bases__[0].__subclasses__()", "import dataclasses\ndataclasses.sys.modules",
    "from dataclasses import sys", "import random\nrandom._os.system('x')",
    "getattr(__builtins__, 'ev' + 'al')", "from math import *", "from . import x",
    "'{0.__class__}'.format(1)", "import typing\ntyping.get_type_hints(object)",
    "import json\njson.codecs.open('x')", "globals()['x'] = 1",
    "self = ().__class__\nx = self.__subclasses__", "g = (i for i in [])\ng.gi_frame.f_builtins",
    "x = 1  # noqa\nprint(undefined_name)  # noqa",
])
def test_dangerous_code_rejected(code):
    assert validate_python(code)["passed"] is False


@pytest.mark.parametrize("code", [
    "import math\n\n\ndef area(r: float) -> float:\n    return math.pi * r * r\n",
    "from dataclasses import dataclass\n\n\n@dataclass\nclass P:\n    x: int = 0\n",
    "class A:\n    def __init__(self):\n        self._v = 1\n\n    def get(self):\n        return self._v\n",
    "from __future__ import annotations\n",
])
def test_ordinary_code_passes(code):
    result = validate_python(code)
    assert result["passed"], result["errors"]


def test_syntax_error_and_ruff_findings():
    assert validate_python("def (:")["errors"][0]["code"] == "python_syntax_error"
    assert any(e["code"] == "ruff_F821" for e in validate_python("print(nope)\n")["errors"])


def test_input_is_only_allowed_for_the_execution_validation_mode():
    code = "value = input()\nprint(value)\n"
    assert not validate_python(code)["passed"]
    assert validate_python(code, allow_input=True)["passed"]


def test_ruff_unavailable_fails_closed(monkeypatch):
    monkeypatch.setattr("app.workers.python.validator._ruff_command", lambda: None)
    assert validate_python("x = 1\n")["passed"] is False


def test_generated_code_is_never_executed(tmp_path):
    marker = tmp_path / "executed"
    validate_python(f"open({str(marker)!r}, 'w').write('x')\n")
    assert not marker.exists()


@pytest.mark.parametrize("code", [
    "import enum\nenum.bltns.eval('1')\n", "from enum import bltns\nbltns.exec('x=1')\n",
    "import fractions\nfractions.operator.attrgetter('x')\n",
    "import functools\n\n\n@functools.singledispatch\ndef f(x):\n    return x\n",
])
def test_stdlib_reexport_bypasses_rejected(code):
    assert validate_python(code)["passed"] is False


def test_no_sensitive_module_is_reachable_from_the_allowlist():
    """Walk every public module attribute the policy would permit, on this interpreter."""
    sensitive = {"os", "posix", "sys", "builtins", "subprocess", "socket", "shutil", "importlib",
                 "inspect", "ctypes", "io", "codecs", "types", "copyreg", "operator", "pathlib", "pickle"}
    queue = [importlib.import_module(m) for m in ALLOWED_IMPORTS - {"__future__"}]
    seen = set()
    while queue:
        module = queue.pop()
        for name, value in vars(module).items():
            if name.startswith("_") or name in BANNED_ATTRS | BANNED_BUILTIN_ATTRS:
                continue
            if isinstance(value, types.ModuleType) and value.__name__ not in seen:
                seen.add(value.__name__)
                assert value.__name__.split(".")[0] not in sensitive, f"{module.__name__}.{name}"
                queue.append(value)

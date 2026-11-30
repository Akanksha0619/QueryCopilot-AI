"""AST + Ruff static validation. Generated code is parsed and linted, NEVER executed or imported."""
import ast
import json
import shutil
import subprocess
import sys

ALLOWED_IMPORTS = frozenset({
    "__future__", "abc", "bisect", "calendar", "cmath", "collections", "dataclasses", "datetime",
    "decimal", "enum", "fractions", "functools", "heapq", "itertools", "json", "math",
    "re", "statistics", "textwrap", "typing",
})
# Any *reference* is rejected, so aliasing (f = eval) cannot slip through.
BANNED_NAMES = frozenset({
    "eval", "exec", "compile", "open", "__import__", "getattr", "setattr", "delattr", "globals",
    "locals", "vars", "input", "breakpoint", "memoryview", "help", "exit", "quit",
    "__builtins__", "__loader__", "__spec__",
})
# Allowed modules re-export others (e.g. dataclasses.sys), and some helpers evaluate strings.
BANNED_ATTRS = frozenset({
    "os", "sys", "builtins", "subprocess", "importlib", "inspect", "ctypes", "socket", "shutil",
    "pathlib", "io", "system", "popen", "modules", "codecs", "types", "copyreg",
    "get_type_hints", "make_dataclass", "ForwardRef", "format_map", "mro",
    "bltns", "operator", "attrgetter", "methodcaller", "decoder", "encoder", "scanner",
    "singledispatch", "singledispatchmethod",
    "f_globals", "f_builtins", "f_locals", "f_back", "gi_frame", "cr_frame", "ag_frame", "tb_frame",
})
# Builtin escapes reached as attributes. "compile" is omitted because re.compile is ordinary code.
BANNED_BUILTIN_ATTRS = frozenset({"eval", "exec", "__import__", "globals", "getattr", "setattr", "delattr"})
SAFE_DUNDERS = frozenset({"__init__", "__name__", "__post_init__", "__doc__"})
MAX_CODE_CHARS = 50_000


def _error(code: str, message: str, line: int | None = None) -> dict:
    return {"code": code, "message": message, "line": line}


def _check_tree(tree: ast.AST, *, allow_input: bool = False) -> list[dict]:
    errors: list[dict] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", None)
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS or "." in alias.name:
                    errors.append(_error("restricted_import", f"Restricted import: {alias.name}", line))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level or module not in ALLOWED_IMPORTS:
                errors.append(_error("restricted_import", f"Restricted import: {module or 'relative import'}", line))
            for alias in node.names:
                name = alias.name
                if name == "*" or name.startswith("_") and module != "__future__" or name in BANNED_ATTRS | BANNED_NAMES:
                    errors.append(_error("restricted_import", f"Restricted imported name: {name}", line))
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES and not (allow_input and node.id == "input"):
            errors.append(_error("dangerous_api", f"Disallowed API: {node.id}", line))
        elif isinstance(node, ast.Attribute):
            private = node.attr.startswith("_") and node.attr not in SAFE_DUNDERS
            # self._value is ordinary Python; dunders stay blocked even on self.
            own = isinstance(node.value, ast.Name) and node.value.id in {"self", "cls"} and not node.attr.startswith("__")
            if node.attr in BANNED_ATTRS | BANNED_BUILTIN_ATTRS or (private and not own):
                errors.append(_error("dangerous_api", f"Disallowed attribute access: {node.attr}", line))
        elif isinstance(node, ast.MatchClass) and any(a.startswith("_") or a in BANNED_ATTRS for a in node.kwd_attrs):
            errors.append(_error("dangerous_api", "Disallowed attribute in match pattern", line))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            # str.format can traverse attributes: "{0.__class__}"
            if "{" in node.value and ("__" in node.value or "._" in node.value):
                errors.append(_error("dangerous_api", "Format string accesses private attributes", line))
    return errors


def _ruff_command() -> list[str] | None:
    found = shutil.which("ruff")
    if found:
        return [found]
    try:
        import ruff  # noqa: F401
    except ImportError:
        return None
    return [sys.executable, "-m", "ruff"]


def run_ruff(code: str) -> list[dict]:
    command = _ruff_command()
    unavailable = [_error("ruff_unavailable", "Ruff could not run, so the code cannot be approved.")]
    if command is None:
        return unavailable
    try:
        result = subprocess.run(  # fixed argv, code goes to stdin for linting only
            [*command, "check", "--isolated", "--no-cache", "--ignore-noqa", "--target-version", "py311",
             "--select", "E9,F,S", "--ignore", "S101,S311", "--output-format", "json",
             "--stdin-filename", "generated.py", "-"],
            input=code, capture_output=True, text=True, timeout=15, check=False)
        if result.returncode not in (0, 1):
            return unavailable
        findings = json.loads(result.stdout or "[]")
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return unavailable
    return [_error(f"ruff_{f.get('code') or 'syntax'}", f["message"], (f.get("location") or {}).get("row"))
            for f in findings]


def validate_python(code: str, *, allow_input: bool = False) -> dict:
    checks = ["python_ast", "import_allowlist", "dangerous_api_policy", "ruff"]
    if len(code) > MAX_CODE_CHARS:
        errors = [_error("too_large", "Generated code is too large.")]
    else:
        try:
            tree = ast.parse(code)
            errors = _check_tree(tree, allow_input=allow_input) + run_ruff(code)
        except SyntaxError as exc:
            errors = [_error("python_syntax_error", f"Python syntax error: {exc.msg}", exc.lineno)]
        except (ValueError, RecursionError, MemoryError):
            errors = [_error("python_unparseable", "The code could not be parsed safely.")]
    return {"passed": not errors, "errors": errors, "warnings": [], "checks": checks,
            "note": "Static validation only. The code was not executed or runtime-tested."}

"""Check the repo's rules that no other tool enforces; prints one `file:line: message` per finding.

- No market-data snapshots from TWS, in any Python file (see AGENTS.md).
- mypy stays strict for every tracked Python file: the settings that make it so stay on, no other
  setting, override, `# mypy:` comment or `no_type_check` loosens it, and no file escapes mypy.
- No pytest setting or `collect_ignore` keeps tests from running.
- The agreed lint rules stay selected, and no other ruff setting ignores them or raises a limit.
- The only suppressions are `type: ignore[code]` and `noqa: CODE`, each for one line and with a written
  reason. That they are still needed is checked by mypy and ruff. Complexity can't be suppressed.
- A Python file in `src` has at most 1,000 lines.
- No notebook, nothing in `data/` and no file over 1 MB is tracked.
"""

import ast
import io
import os
import re
import subprocess
import sys
import tokenize
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

SNAPSHOT_METHODS = {"reqTickers", "reqTickersAsync"}  # ib_async takes snapshots inside these
SNAPSHOT_FLAGS = {"snapshot", "regulatorySnapshot"}

MAX_LINES_IN_SRC = 1000
MAX_BYTES = 1_000_000

# Any mypy setting that is not named here counts as looser until it is added on purpose.
REQUIRED_MYPY_SETTINGS = ("strict", "warn_unreachable")
REQUIRED_ERROR_CODES = {"ignore-without-code", "truthy-bool"}
SAFE_MYPY_SETTINGS = {*REQUIRED_MYPY_SETTINGS, "enable_error_code", "files", "overrides"}
# For a library without type information or stubs, as in {"module": ["lib.*"], "ignore_missing_imports": True}.
ALLOWED_OVERRIDES: list[dict[str, object]] = []

COMPLEXITY_RULES = {"C901", "PLR0911", "PLR0912", "PLR0915"}
OTHER_LINT_RULES = {"E4", "E7", "E9", "F", "I", "B", "S", "BLE", "PGH", "ASYNC", "RUF100", "RUF102"}
REQUIRED_LINT_RULES = OTHER_LINT_RULES | COMPLEXITY_RULES
ALLOWED_LINT_IGNORES = {"S101"}
REQUIRED_RUFF_SETTINGS = {
    "line-length": 120,
    "exclude": [".venv", "*.ipynb", ".ipynb_checkpoints", "data/*"],
    "respect-gitignore": False,
}
# Any other ruff setting counts as looser until it is added here.
SAFE_RUFF_SETTINGS = {"src", "lint"}

REQUIRED_PYTEST_SETTINGS = {"testpaths": ["tests"], "pythonpath": ["tools"], "addopts": ["--strict-markers"]}
OTHER_PYTEST_CONFIGS = {"pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml", "tox.ini", "setup.cfg"}
SKIPPED_BY_MYPY = {"site-packages", "node_modules", "__pycache__"}  # and hidden folders

# mypy has a check for this too, but skips the whole file if such a comment is at its top.
IGNORE_WITHOUT_CODE = re.compile(r"#\s*type\s*:\s*ignore\b(?!\s*\[[^]]*\w[^]]*\])", re.IGNORECASE)
_SUPPRESSION = r"#\s*(?:type\s*:\s*ignore|noqa)\b"
# The reason is a comment of its own right after the suppression, with at least one letter.
SUPPRESSION_WITHOUT_REASON = re.compile(rf"{_SUPPRESSION}[^#]*+(?!(?!{_SUPPRESSION})#[^#]*[^\W\d_])", re.IGNORECASE)
SUPPRESSION_WITH_CODES = re.compile(rf"{_SUPPRESSION}([^#]*)", re.IGNORECASE)
# Comments that steer ruff's linter, import sorting or formatter, most of them for many lines.
TOOL_COMMENT = re.compile(r"#\s*(?:ruff|flake8|isort|fmt|yapf)\s*:", re.IGNORECASE)


def _files(root: Path, *, tracked_only: bool = False) -> list[Path]:
    """The files of the repo, relative to `root`.

    A temporary checkout has no .git and holds only tracked files and a link to the .venv."""
    if (root / ".git").exists():
        others = [] if tracked_only else ["--others", "--exclude-standard"]
        listed = subprocess.run(  # noqa: S603  # fixed arguments
            ["git", "ls-files", "-z", "--cached", *others],  # noqa: S607  # whichever git the developer uses
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.split("\0")
        paths = {Path(name) for name in listed if name}
    else:
        paths = {path.relative_to(root) for path in root.rglob("*")} - {Path(".venv")}
    return sorted(path for path in paths if (root / path).is_symlink() or (root / path).is_file())


def _python_files(root: Path, *, tracked_only: bool = False) -> list[Path]:
    files = _files(root, tracked_only=tracked_only)
    return [path for path in files if path.suffix in {".py", ".pyi"} and (root / path).is_file()]


def _is_false(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is False


def _requests_snapshot(call: ast.Call) -> bool:
    """Whether a reqMktData call may set a snapshot flag.

    The flags come third in ib_async, and fourth in the native API and `ib.client`, after the tick list.
    So from the third argument on, only a literal False, string or list is known not to ask for a snapshot.
    Arguments hidden in *args or **kwargs can't be checked, so they count as a snapshot."""
    if any(isinstance(arg, ast.Starred) for arg in call.args):
        return True
    for arg in call.args[2:]:
        is_text = isinstance(arg, ast.Constant) and isinstance(arg.value, str)
        if not (_is_false(arg) or is_text or isinstance(arg, ast.List)):
            return True
    return any(k.arg is None or (k.arg in SNAPSHOT_FLAGS and not _is_false(k.value)) for k in call.keywords)


def _code_findings(tree: ast.Module) -> Iterator[tuple[int, str]]:
    called = {id(node.func): node for node in ast.walk(tree) if isinstance(node, ast.Call)}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute | ast.alias | ast.Name):
            continue
        name = node.attr if isinstance(node, ast.Attribute) else node.name if isinstance(node, ast.alias) else ""
        if name in SNAPSHOT_METHODS:
            yield node.lineno, "market-data snapshot requested; use a stream instead (see AGENTS.md)"
        elif name == "reqMktData" and id(node) not in called:
            yield node.lineno, "call `reqMktData` directly, so that its snapshot flags can be checked"
        elif name == "reqMktData" and _requests_snapshot(called[id(node)]):
            yield node.lineno, "market-data snapshot requested; use a stream with literal flags (see AGENTS.md)"
        elif name == "no_type_check":
            yield node.lineno, "`no_type_check` switches the type check off"
        elif isinstance(node, ast.Name) and node.id in {"collect_ignore", "collect_ignore_glob"}:
            yield node.lineno, f"`{node.id}` keeps tests from running"


def _comment_findings(source: str) -> Iterator[tuple[int, str]]:
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.COMMENT:
            continue
        line, comment = token.start[0], token.string
        codes = " ".join(SUPPRESSION_WITH_CODES.findall(comment))
        if TOOL_COMMENT.search(comment):
            yield line, "comments that steer ruff are not allowed; put `# noqa: CODE  # reason` on the line itself"
        if IGNORE_WITHOUT_CODE.search(comment):
            yield line, "`type: ignore` without an error code; name it, as in `type: ignore[arg-type]`"
        if "RUF100" in codes:
            yield line, "RUF100 finds suppressions that are no longer needed; don't suppress it"
        if any(rule in codes for rule in COMPLEXITY_RULES):
            yield line, "a complexity limit can't be suppressed; split the code instead"
        if SUPPRESSION_WITHOUT_REASON.search(comment):
            yield line, "this suppression has no reason; add it, as in `# noqa: S603  # fixed arguments`"


def _source_findings(source: str) -> Iterator[tuple[int, str]]:
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        yield error.lineno or 1, f"can't be parsed: {error.msg}"
        return
    yield from _code_findings(tree)
    yield from _comment_findings(source)
    for number, text in enumerate(source.split("\n"), 1):
        if text.startswith("# mypy: "):  # mypy reads these comments only in this exact form
            yield number, "`# mypy:` comments are not allowed: they can loosen the strict type check"


def _line_of(text: str, start: str) -> int:
    """The first line of pyproject.toml that begins with `start`, or 1."""
    return next((n for n, line in enumerate(text.splitlines(), 1) if line.startswith(start)), 1)


def _mypy_findings(text: str, config: dict[str, Any]) -> Iterator[tuple[int, str]]:
    """Whatever loosens strict typing in pyproject.toml."""
    section = _line_of(text, "[tool.mypy]")
    for required in REQUIRED_MYPY_SETTINGS:
        if config.get(required) is not True:
            yield section, f"mypy's `{required}` must be true"
    missing = REQUIRED_ERROR_CODES - set(config.get("enable_error_code", []))
    if missing:
        yield section, f"mypy's `enable_error_code` must have {', '.join(sorted(missing))}"
    for setting in sorted(config.keys() - SAFE_MYPY_SETTINGS):
        yield _line_of(text, setting), f"mypy setting `{setting}` may loosen the strict type check"
    for override in config.get("overrides", []):
        if override not in ALLOWED_OVERRIDES:
            line = _line_of(text, "[[tool.mypy.overrides]]")
            yield line, f"mypy override for {override.get('module')} may loosen the strict type check"


def _ruff_findings(text: str, config: dict[str, Any]) -> Iterator[tuple[int, str]]:
    """Whatever loosens the lint and format checks in pyproject.toml."""
    lint: dict[str, Any] = config.get("lint", {})
    missing = REQUIRED_LINT_RULES - set(lint.get("select", []))
    if missing:
        yield _line_of(text, "select"), f"ruff's `select` must have {', '.join(sorted(missing))}"
    loose = [name for name, value in REQUIRED_RUFF_SETTINGS.items() if config.get(name) != value]
    loose += sorted(config.keys() - REQUIRED_RUFF_SETTINGS.keys() - SAFE_RUFF_SETTINGS)
    if not set(lint.get("ignore", [])) <= ALLOWED_LINT_IGNORES:
        loose.append("lint.ignore")
    loose += [f"lint.{name}" for name in sorted(lint.keys() - {"select", "ignore"})]
    for setting in loose:
        line = _line_of(text, setting.removeprefix("lint."))
        yield line, f"ruff setting `{setting}` may loosen the checks; undo the change and fix the code instead"


def _pytest_findings(text: str, config: dict[str, Any]) -> Iterator[tuple[int, str]]:
    """Whatever could keep tests from running in pyproject.toml. Only the markers are free."""
    settings = {name: value for name, value in config.get("ini_options", {}).items() if name != "markers"}
    if settings != REQUIRED_PYTEST_SETTINGS or config.keys() != {"ini_options"}:
        yield _line_of(text, "[tool.pytest"), f"pytest's settings must be {REQUIRED_PYTEST_SETTINGS} and `markers`"


def _is_python_script(path: Path) -> bool:
    """Whether a file without a Python suffix starts with a `#!` line for Python."""
    if path.suffix in {".py", ".pyi"} or not path.is_file():
        return False
    with path.open("rb") as file:
        first_line = file.readline(200)
    return first_line.startswith(b"#!") and b"python" in first_line


def _tracked_file_findings(root: Path) -> Iterator[str]:
    for path in _files(root, tracked_only=True):
        if path.suffix.lower() == ".ipynb":
            yield f"{path}:1: notebooks are not tracked; move the code to a typed module or script"
        if path.parts[0].lower() == "data":
            yield f"{path}:1: market data and backtest output are not tracked; tests use small fixtures in tests/"
        elif os.lstat(root / path).st_size > MAX_BYTES:
            yield f"{path}:1: over 1 MB; large files are not tracked"
        if path.name in OTHER_PYTEST_CONFIGS:
            yield f"{path}:1: pytest is configured only in pyproject.toml"
        if path.suffix == ".pyi" and (root / path.with_suffix(".py")).exists():
            yield f"{path}:1: hides the types of {path.with_suffix('.py').name} from mypy; annotate that file instead"
        if _is_python_script(root / path):
            yield f"{path}:1: a Python script without the suffix .py escapes the checks"


def _is_type_checked(path: Path, mypy_files: list[str]) -> bool:
    """Whether mypy finds the file by itself."""
    skipped = any(part.startswith(".") or part in SKIPPED_BY_MYPY for part in path.parts)
    return not skipped and any(path.is_relative_to(folder) for folder in mypy_files)


def findings(root: Path) -> list[str]:
    config_text = (root / "pyproject.toml").read_text(encoding="utf-8")
    tools: dict[str, Any] = tomllib.loads(config_text).get("tool", {})
    mypy: dict[str, Any] = tools.get("mypy", {})
    in_config = [
        *_mypy_findings(config_text, mypy),
        *_ruff_findings(config_text, tools.get("ruff", {})),
        *_pytest_findings(config_text, tools.get("pytest", {})),
    ]
    found = [f"pyproject.toml:{line}: {message}" for line, message in in_config]
    found += _tracked_file_findings(root)
    for path in _python_files(root):
        source = (root / path).read_text(encoding="utf-8")
        found += [f"{path}:{line}: {message}" for line, message in sorted(_source_findings(source))]
        length = len(io.StringIO(source).readlines())
        if path.parts[0] == "src" and length > MAX_LINES_IN_SRC:
            found.append(f"{path}:{length}: {length} lines, but a file in src may have {MAX_LINES_IN_SRC}; split it")
    for path in _python_files(root, tracked_only=True):
        if not _is_type_checked(path, mypy.get("files", [])):
            found.append(f"{path}:1: mypy skips this folder, so the file's types are not checked")
    return found


if __name__ == "__main__":
    problems = findings(ROOT)
    print("\n".join(problems) or "no findings")
    sys.exit(1 if problems else 0)

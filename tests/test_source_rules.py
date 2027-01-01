"""tools/check_source_rules.py: each rule on a small tree of its own. tools/check.sh runs it on the repo."""

from pathlib import Path

import pytest

import check_source_rules
from check_source_rules import findings

CONFIG = """\
[tool.mypy]
strict = true
warn_unreachable = true
enable_error_code = ["ignore-without-code", "truthy-bool"]
files = ["src", "tests"]

[tool.ruff]
line-length = 120
src = ["src", "tests"]
exclude = [".venv", "*.ipynb", ".ipynb_checkpoints", "data/*"]
respect-gitignore = false

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "B", "S", "BLE", "PGH", "ASYNC", "RUF100", "RUF102",
    "C901", "PLR0911", "PLR0912", "PLR0915"]
ignore = ["S101"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["tools"]
addopts = ["--strict-markers"]
markers = ["online: needs TWS"]
"""


def _findings(root: Path, source: str = "", *, name: str = "src/a.py", config: str = CONFIG) -> list[str]:
    (root / "pyproject.toml").write_text(config)
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)
    return findings(root)


@pytest.mark.parametrize(
    "call",
    [
        "ib.reqTickers(contract)",
        "client.reqMktData(contract, '', True)",  # ib_async's IB under another name
        "app.reqMktData(1, contract, '', True, False, [])",
        "await ib.reqTickersAsync(contract)",
        "take = ib.reqTickers",
        "ib.reqMktData(contract, snapshot=True)",
        "ib.reqMktData(contract, regulatorySnapshot=True)",
        "ib.reqMktData(contract, '', True)",
        "ib.reqMktData(contract, '', False, True)",
        "ib.reqMktData(contract, snapshot=flag)",
        "ib.reqMktData(*args)",
        "ib.reqMktData(contract, **options)",
        "ib.client.reqMktData(1, contract, '', True, False, [])",
        "ib.client.reqMktData(1, contract, '', False, True, [])",
    ],
)
def test_a_snapshot_request_is_found(tmp_path: Path, call: str) -> None:
    (found,) = _findings(tmp_path, f"\n{call}\n")
    assert found.startswith("src/a.py:2: market-data snapshot requested")


@pytest.mark.parametrize("source", ["req = ib.reqMktData", "partial(ib.reqMktData, snapshot=True)(contract)"])
def test_an_indirect_market_data_request_is_found(tmp_path: Path, source: str) -> None:
    (found,) = _findings(tmp_path, source)
    assert found.startswith("src/a.py:1: call `reqMktData` directly")


@pytest.mark.parametrize(
    "call",
    [
        "ib.reqMktData(contract)",
        "ib.reqMktData(contract, '233', False, False)",
        "ib.reqMktData(contract, snapshot=False, regulatorySnapshot=False)",
        "ib.client.reqMktData(1, contract, '', False, False, [])",
        "app.reqMktData(1, contract, '233', False, False, [])",
        "ib.reqHistoricalData(contract, '', '1 D', '1 min', 'TRADES', True)",
        "snapshot = account.snapshot()",
    ],
)
def test_streams_and_historical_bars_are_allowed(tmp_path: Path, call: str) -> None:
    assert _findings(tmp_path, call) == []


@pytest.mark.parametrize("name", ["probe.py", "new/probe.py", ".hidden/probe.py"])
def test_a_snapshot_request_is_found_in_any_folder(tmp_path: Path, name: str) -> None:
    assert f"{name}:1: market-data snapshot" in "\n".join(_findings(tmp_path, "ib.reqTickers()", name=name))


@pytest.mark.parametrize(
    ("source", "line"),
    [
        ("# type: ignore  # why\nx = 1", 1),
        ("# type: ignore  # why  # noqa: PGH003  # why\nx = 1", 1),  # hides itself from mypy and ruff
        ("x = 1\ny = 2  # type: ignore  # why", 2),
        ("x = 1  # type: ignore[]  # why", 1),
        ("x = 1  #type:ignore  # why", 1),
    ],
)
def test_an_ignore_without_an_error_code_is_found(tmp_path: Path, source: str, line: int) -> None:
    (found,) = _findings(tmp_path, source)
    assert found.startswith(f"src/a.py:{line}: `type: ignore` without an error code")


@pytest.mark.parametrize(
    ("source", "line"),
    [
        ("x = 1  # type: ignore[arg-type]", 1),
        ("x = 1\ny = 2  #type:ignore[arg-type]", 2),
        ("x = 1  # type: ignore[arg-type]  #", 1),
        ("x = 1  # type: ignore[arg-type]  # 1", 1),
        ("x = 1  # type: ignore[arg-type]  # noqa: F401  # why", 1),  # the reason belongs to the noqa
        ("x = 1  # noqa: F401", 1),
        ("x = 1  # NOQA:F401", 1),
        ("x = 1  # noqa: F401 why", 1),
        ("x = 1  # why  # noqa: F401", 1),
        ("x = 1  # noqa: F401  # type: ignore[arg-type]  # why", 1),
    ],
)
def test_a_suppression_without_a_reason_is_found(tmp_path: Path, source: str, line: int) -> None:
    (found,) = _findings(tmp_path, source)
    assert found.startswith(f"src/a.py:{line}: this suppression has no reason")


@pytest.mark.parametrize(
    "source",
    [
        "x = 1  # type: ignore[arg-type]  # why",
        "x = 1  # type: ignore[arg-type, misc]  # why",
        "x = 1  # noqa: F401  # why",
        "x = 1  # noqa: F401, S603  # why",
        "x = 1  # type: ignore[arg-type]  # why  # noqa: F401  # why",
        "'# type: ignore'",
        "'# noqa: F401'",
        "'# fmt: off'",
    ],
)
def test_a_suppression_with_a_reason_is_allowed(tmp_path: Path, source: str) -> None:
    assert _findings(tmp_path, source) == []


@pytest.mark.parametrize(
    "comment",
    [
        "# ruff: noqa",
        "# ruff: noqa: F401  # why",
        "#ruff:noqa:F401  # why",
        "# flake8: noqa: F401  # why",
        "# ruff: file-ignore[F401]  # why",
        "# ruff: disable[F401]  # why",
        "# ruff: ignore[F401]  # why",
        "# ruff: isort: skip_file",
        "# isort: off",
        "# fmt: off",
        "x = 1  # fmt: skip",
        "# yapf: disable",
    ],
)
def test_a_comment_that_steers_ruff_is_found(tmp_path: Path, comment: str) -> None:
    (found,) = _findings(tmp_path, f"\n{comment}\n")
    assert found.startswith("src/a.py:2: comments that steer ruff are not allowed")


def test_hiding_that_a_suppression_is_unused_is_found(tmp_path: Path) -> None:
    (found,) = _findings(tmp_path, "x = 1  # noqa: F401, RUF100  # why")
    assert found.startswith("src/a.py:1: RUF100 finds suppressions that are no longer needed")


@pytest.mark.parametrize("name", ["src/a.py", "tests/a.py"])
@pytest.mark.parametrize("codes", ["C901", "PLR0911", "F401, PLR0912", "F401PLR0915"])  # ruff reads joined codes too
def test_a_complexity_limit_cannot_be_suppressed(tmp_path: Path, name: str, codes: str) -> None:
    (found,) = _findings(tmp_path, f"x = 1  # noqa: {codes}  # why", name=name)
    assert found.startswith(f"{name}:1: a complexity limit can't be suppressed")


@pytest.mark.parametrize("settings", ["ignore-errors", "disallow-untyped-defs=False", "warn-unreachable"])
def test_a_mypy_comment_is_found(tmp_path: Path, settings: str) -> None:
    (found,) = _findings(tmp_path, f"\n# mypy: {settings}\n")
    assert found.startswith("src/a.py:2: `# mypy:` comments are not allowed")


@pytest.mark.parametrize("source", ["from typing import no_type_check", "@typing.no_type_check\ndef a(): pass"])
def test_no_type_check_is_found(tmp_path: Path, source: str) -> None:
    (found,) = _findings(tmp_path, source)
    assert found.endswith("`no_type_check` switches the type check off")


@pytest.mark.parametrize("setting", ["strict", "warn_unreachable"])
@pytest.mark.parametrize("replacement", ["{} = false", ""])
def test_a_required_setting_switched_off_is_found(tmp_path: Path, setting: str, replacement: str) -> None:
    config = CONFIG.replace(f"{setting} = true", replacement.format(setting))
    assert _findings(tmp_path, config=config) == [f"pyproject.toml:1: mypy's `{setting}` must be true"]


@pytest.mark.parametrize(
    ("replacement", "missing"),
    [
        ('enable_error_code = ["truthy-bool"]', "ignore-without-code"),
        ('enable_error_code = ["ignore-without-code"]', "truthy-bool"),
        ("", "ignore-without-code, truthy-bool"),
    ],
)
def test_a_required_error_code_switched_off_is_found(tmp_path: Path, replacement: str, missing: str) -> None:
    config = CONFIG.replace('enable_error_code = ["ignore-without-code", "truthy-bool"]', replacement)
    assert _findings(tmp_path, config=config) == [f"pyproject.toml:1: mypy's `enable_error_code` must have {missing}"]


@pytest.mark.parametrize(
    "setting",
    ["ignore_errors = true", "warn_return_any = false", 'disable_error_code = ["misc"]', 'exclude = ["src/a.py"]'],
)
def test_any_other_mypy_setting_is_found(tmp_path: Path, setting: str) -> None:
    (found,) = _findings(tmp_path, config=CONFIG.replace("strict = true", f"strict = true\n{setting}"))
    assert f"mypy setting `{setting.split()[0]}` may loosen the strict type check" in found


def test_more_mypy_error_codes_are_allowed(tmp_path: Path) -> None:
    config = CONFIG.replace('"truthy-bool"]', '"truthy-bool", "possibly-undefined"]')
    assert _findings(tmp_path, config=config) == []


def test_an_override_must_be_allowed_on_purpose(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = CONFIG + '\n[[tool.mypy.overrides]]\nmodule = "lib"\nignore_missing_imports = true\n'
    (found,) = _findings(tmp_path, config=config)
    assert found.endswith("mypy override for lib may loosen the strict type check")
    allowed = [{"module": "lib", "ignore_missing_imports": True}]
    monkeypatch.setattr(check_source_rules, "ALLOWED_OVERRIDES", allowed)
    assert _findings(tmp_path, config=config) == []


@pytest.mark.parametrize("rule", ["E4", "S", "RUF100", "C901", "PLR0911", "PLR0912", "PLR0915"])
def test_an_agreed_lint_rule_that_is_not_selected_is_found(tmp_path: Path, rule: str) -> None:
    (found,) = _findings(tmp_path, config=CONFIG.replace(f'"{rule}"', '"W"'))
    assert found.endswith(f"ruff's `select` must have {rule}")


def test_more_lint_rules_are_allowed(tmp_path: Path) -> None:
    assert _findings(tmp_path, config=CONFIG.replace('"C901"', '"C901", "PLR0913"')) == []


@pytest.mark.parametrize(
    ("old", "new", "setting"),
    [
        ('ignore = ["S101"]', 'ignore = ["S101", "C901"]', "lint.ignore"),
        ('ignore = ["S101"]', 'extend-ignore = ["C901"]', "lint.extend-ignore"),
        ('ignore = ["S101"]', 'per-file-ignores = { "src/*" = ["C901"] }', "lint.per-file-ignores"),
        ('ignore = ["S101"]', "mccabe.max-complexity = 50", "lint.mccabe"),
        ('ignore = ["S101"]', "[tool.ruff.lint.pylint]\nmax-branches = 50", "lint.pylint"),
        ('ignore = ["S101"]', '[tool.ruff.format]\nexclude = ["src"]', "format"),
        ("line-length = 120", "line-length = 200", "line-length"),
        ("respect-gitignore = false", 'respect-gitignore = false\nignore = ["C901"]', "ignore"),  # the old place
        ("respect-gitignore = false", 'respect-gitignore = false\nextend = "other.toml"', "extend"),
        ("respect-gitignore = false", 'respect-gitignore = false\nextend-exclude = ["src"]', "extend-exclude"),
        ('exclude = [".venv", ', 'exclude = [".venv", "src", ', "exclude"),
        ("respect-gitignore = false", "", "respect-gitignore"),
    ],
)
def test_a_ruff_setting_that_loosens_is_found(tmp_path: Path, old: str, new: str, setting: str) -> None:
    (found,) = _findings(tmp_path, config=CONFIG.replace(old, new))
    assert f"ruff setting `{setting}` may loosen the checks" in found


def test_a_file_in_src_may_have_1000_lines(tmp_path: Path) -> None:
    assert _findings(tmp_path, "x = 1\n" * 1000) == []
    (found,) = _findings(tmp_path, "x = 1\n" * 1000 + "x = 1")
    assert found.startswith("src/a.py:1001: 1001 lines, but a file in src may have 1000; split it")


def test_a_file_outside_src_may_be_longer(tmp_path: Path) -> None:
    assert _findings(tmp_path, "x = 1\n" * 1001, name="tests/a.py") == []


@pytest.mark.parametrize(
    "name", ["setup.py", "scripts/run.py", "tests/.hidden/a.py", "src/site-packages/a.py", "tests/node_modules/a.py"]
)
def test_a_file_outside_mypys_scope_is_found(tmp_path: Path, name: str) -> None:
    (found,) = _findings(tmp_path, name=name)
    assert found.startswith(f"{name}:1: mypy skips this folder")


def test_a_stub_that_hides_a_module_is_found(tmp_path: Path) -> None:
    assert _findings(tmp_path, name="src/a.pyi") == []
    (found,) = _findings(tmp_path, name="src/a.py")
    assert found.startswith("src/a.pyi:1: hides the types of a.py")


def test_a_python_script_without_suffix_is_found(tmp_path: Path) -> None:
    (found,) = _findings(tmp_path, "#!/usr/bin/env python3\n", name="tools/fetch")
    assert found.startswith("tools/fetch:1: a Python script without the suffix .py")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('"--strict-markers"]', '"--strict-markers", "--collect-only"]'),
        ('testpaths = ["tests"]', 'testpaths = ["tests/a"]'),
        ("[tool.pytest.ini_options]", '[tool.pytest.ini_options]\npython_files = ["a.py"]'),
        ("[tool.pytest.ini_options]", "[tool.pytest]"),
    ],
)
def test_a_changed_pytest_setting_is_found(tmp_path: Path, old: str, new: str) -> None:
    (found,) = _findings(tmp_path, config=CONFIG.replace(old, new))
    assert "pytest's settings must be" in found


def test_other_ways_to_switch_tests_off_are_found(tmp_path: Path) -> None:
    (found,) = _findings(tmp_path, 'collect_ignore = ["test_a.py"]', name="tests/conftest.py")
    assert found.startswith("tests/conftest.py:1: `collect_ignore` keeps tests from running")
    assert "pytest.ini:1: pytest is configured only in pyproject.toml" in _findings(tmp_path, name="pytest.ini")


@pytest.mark.parametrize(
    ("name", "size", "message"),
    [
        ("research/a.ipynb", 2, "notebooks are not tracked"),
        ("data/es.csv", 2, "market data and backtest output are not tracked"),
        ("tests/es.csv", 1_000_001, "over 1 MB"),
    ],
)
def test_a_file_that_must_not_be_tracked_is_found(tmp_path: Path, name: str, size: int, message: str) -> None:
    (found,) = _findings(tmp_path, "x" * size, name=name)
    assert found.startswith(f"{name}:1: {message}")


@pytest.mark.parametrize("name", ["tests/es.csv", "src/pairs/data/a.py"])
def test_small_fixtures_and_a_package_named_data_are_allowed(tmp_path: Path, name: str) -> None:
    assert _findings(tmp_path, name=name) == []


def test_a_tracked_link_to_a_data_folder_is_found(tmp_path: Path) -> None:
    (tmp_path / "data").symlink_to(tmp_path.parent)
    (found,) = _findings(tmp_path)
    assert found.startswith("data:1: market data")


def test_a_file_that_cannot_be_parsed_is_found(tmp_path: Path) -> None:
    (found,) = _findings(tmp_path, "x = 1\ndef\n")
    assert found.startswith("src/a.py:2: can't be parsed")

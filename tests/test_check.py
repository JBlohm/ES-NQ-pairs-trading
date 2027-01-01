"""tools/check.sh and the git hooks, run on small repos that hold this repo's tools and settings."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
NO_COMMIT = "0" * 40


class Repo:
    """A git repo with a `pairs` package of its own; its .venv is the one that runs these tests."""

    def __init__(self, folder: Path, mypy_cache: Path) -> None:
        self.path = folder / "repo"
        self.temp = folder / "temp"  # where check.sh puts its checkouts
        self.temp.mkdir()
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")} | {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "MYPY_CACHE_DIR": str(mypy_cache),
            "TMPDIR": str(self.temp),
        }
        for name in ("tools", ".githooks"):
            shutil.copytree(ROOT / name, self.path / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("pyproject.toml", "uv.lock", ".gitignore"):
            shutil.copy(ROOT / name, self.path / name)
        self.write("src/pairs/__init__.py", 'ORIGIN = "this repo"\n')
        self.write("src/pairs/py.typed", "")
        self.write("tests/test_it.py", "def test_it() -> None:\n    pass\n")
        (self.path / ".venv").symlink_to(sys.prefix)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.excludesFile", os.devnull)
        self.commit()

    def write(self, name: str, text: str) -> None:
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def git(self, *args: str) -> str:
        done = subprocess.run(  # noqa: S603  # the arguments are the tests' own
            ["git", *args],  # noqa: S607  # whichever git the developer uses
            cwd=self.path,
            env=self.env,
            capture_output=True,
            text=True,
        )
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def commit(self) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "Test")
        return self.git("rev-parse", "HEAD")

    def check(self, stage: str, *, stdin: str = "", cwd: Path | None = None, **env: str) -> tuple[int, str]:
        """Exit code and output; also checks that no temporary checkout is left."""
        done = subprocess.run(  # noqa: S603  # the arguments are the tests' own
            ["tools/check.sh", stage],  # noqa: S607  # relative to cwd, to run that worktree's script
            cwd=cwd or self.path,
            env=self.env | env,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        assert list(self.temp.glob("pairs-check.*")) == []
        return done.returncode, done.stdout


@pytest.fixture(scope="session")
def mypy_cache(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("mypy_cache")


@pytest.fixture
def repo(tmp_path: Path, mypy_cache: Path) -> Repo:
    return Repo(tmp_path, mypy_cache)


TYPE_ERROR = 'x: int = "text"\n'
COMPLEX = "def a(x: int) -> int:{}\n" + "    if x:\n        x += 1\n" * 11 + "    return x\n"  # 12, limit 10


def test_a_pushed_checkout_imports_its_own_pairs(repo: Repo) -> None:
    # The .venv's editable install points at another pairs, and the working tree holds a third one.
    repo.write("tests/test_it.py", 'import pairs\n\n\ndef test_it() -> None:\n    assert pairs.ORIGIN == "this repo"\n')
    sha = repo.commit()
    repo.write("src/pairs/__init__.py", 'ORIGIN = "uncommitted"\n')
    status, output = repo.check("pushed", stdin=f"refs/heads/main {sha} refs/heads/main {NO_COMMIT}\n")
    assert status == 0, output
    assert "1 passed" in output
    assert repo.check("full")[0] == 1


def test_a_linked_worktree_uses_the_main_venv_and_its_own_pairs(repo: Repo, tmp_path: Path) -> None:
    linked = tmp_path / "linked"
    repo.git("worktree", "add", "-q", str(linked))
    (linked / "src/pairs/__init__.py").write_text('ORIGIN = "linked"\n')
    (linked / "tests/test_it.py").write_text(
        'import pairs\n\n\ndef test_it() -> None:\n    assert pairs.ORIGIN == "linked"\n'
    )
    status, output = repo.check("full", cwd=linked)
    assert status == 0, output


def test_a_forgotten_new_module_is_found(repo: Repo) -> None:
    # The .venv's editable install has a `pairs`, but this commit doesn't.
    repo.git("rm", "-rq", "src/pairs")
    repo.write("src/other.py", "")
    repo.write("tests/test_it.py", "import pairs\n\nprint(pairs.__name__)\n")
    repo.git("add", "-A")
    status, output = repo.check("staged")
    assert status == 1
    assert 'Cannot find implementation or library stub for module named "pairs"' in output
    assert output.endswith("FAILED: types\n")


@pytest.mark.parametrize(
    ("name", "text", "failed"),
    [
        ("src/pairs/a.py", TYPE_ERROR, "types"),
        ("tools/a.py", TYPE_ERROR, "types"),
        ("script.py", "", "source rules"),
        ("src/pairs/a.py", "import os\n", "lint"),
        ("tests/test_a.py", "import os\n", "lint"),
        ("tools/a.py", "import os  # noqa: F401\n", "source rules"),  # a suppression without a reason
        ("tools/a.py", 'x: int = ""  # type: ignore[assignment]\n', "source rules"),
        ("tools/a.py", "import os  # noqa  # why\n", "lint"),  # without a code
        ("tools/a.py", 'x: int = ""  # type: ignore  # why\n', "lint, source rules, types"),
        ("tools/a.py", 'x: int = ""  # type: ignore[]  # why\n', "source rules, types"),
        ("tools/a.py", "x = 1  # noqa: F401  # why\n", "lint"),  # unused
        ("tools/a.py", "x = 1  # noqa: XYZ123  # why\n", "lint"),  # an unknown code
        ("tools/a.py", "x = 1  # type: ignore[assignment]  # why\n", "types"),
        ("tools/a.py", "def a() -> int:\n    return 1\n    print()\n", "types"),  # unreachable
        ("tools/a.py", "print(ValueError() or 1)\n", "types"),  # always true
        ("tools/dist/a.py", "import os\n", "lint"),  # a folder that ruff skips by default
        ("src/pairs/a.py", "x=1\n", "format"),
        ("src/pairs/a.py", COMPLEX.format(""), "lint"),
        ("src/pairs/a.py", COMPLEX.format("  # noqa: C901  # why"), "source rules"),  # can't be suppressed
        ("src/pairs/a.py", "# ruff: noqa: C901  # why\n" + COMPLEX.format(""), "source rules"),
        ("src/pairs/a.py", "x = 1\n" * 1001, "source rules"),
        ("tests/test_a.py", "def test_a() -> None:\n    raise ValueError\n", "unit tests"),
    ],
)
def test_a_single_failed_check_fails_the_run(repo: Repo, name: str, text: str, failed: str) -> None:
    repo.write(name, text)
    repo.git("add", "-A")
    status, output = repo.check("full")
    assert status == 1
    assert output.endswith(f"check (full): FAILED: {failed}\n")


def test_packages_that_differ_from_the_lock_file_are_named(repo: Repo) -> None:
    lock = (repo.path / "uv.lock").read_text()
    before, package, after = lock.partition('name = "pytest"\nversion = "')
    assert package
    repo.write("uv.lock", f"{before}{package}0.0.1{after[after.index('"') :]}")
    status, output = repo.check("full")
    assert status == 1
    assert "pytest: uv.lock has 0.0.1, installed is " in output
    assert "uv sync" in output
    assert output.endswith("FAILED: environment\n")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("dependencies = []", 'dependencies = ["numpy"]', "uv.lock doesn't fit pyproject.toml (dependencies)"),
        ('"pytest==', '"pytest>=', "uv.lock doesn't fit pyproject.toml (dev)"),
        ('">=3.14"', '">=3.15"', "uv.lock doesn't fit pyproject.toml (requires-python)"),
    ],
)
def test_a_lock_file_that_does_not_fit_the_project_is_found(repo: Repo, old: str, new: str, message: str) -> None:
    config = (repo.path / "pyproject.toml").read_text()
    assert old in config
    repo.write("pyproject.toml", config.replace(old, new))
    status, output = repo.check("fast")
    assert status == 1
    assert message in output


def test_a_test_file_that_hangs_on_import_is_stopped_and_named(repo: Repo) -> None:
    repo.write("tests/test_slow.py", "import time\n\ntime.sleep(60)\n")
    status, output = repo.check("full", TEST_TIME_LIMIT="2")
    assert status == 1
    assert "test_slow.py" in output


def test_processes_that_a_test_leaves_running_are_stopped(repo: Repo) -> None:
    repo.write(
        "tests/test_it.py",
        "import subprocess\nfrom pathlib import Path\n\n\ndef test_it() -> None:\n"
        '    child = subprocess.Popen(["/bin/sleep", "60"])\n'
        '    Path("child.txt").write_text(str(child.pid))\n',
    )
    status, output = repo.check("full")
    assert "unit tests" in output
    child = int((repo.path / "child.txt").read_text())
    for _ in range(50):  # the system needs a moment to clear it away
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    pytest.fail(f"still running after exit code {status}")


def test_a_hanging_test_is_stopped_and_named(repo: Repo) -> None:
    repo.write("tests/test_slow.py", "import time\n\n\ndef test_that_hangs() -> None:\n    time.sleep(60)\n")
    status, output = repo.check("full", TEST_TIME_LIMIT="1")
    assert status == 1
    assert "Timeout" in output
    assert "test_that_hangs" in output


def test_online_tests_never_run(repo: Repo) -> None:
    repo.write(
        "tests/test_online.py",
        "import pytest\n\n\n@pytest.mark.online\ndef test_order() -> None:\n    raise ValueError\n",
    )
    status, output = repo.check("full", PYTEST_ADDOPTS="-m online")
    assert status == 0, output
    assert "1 deselected" in output


def test_an_unstaged_fix_does_not_rescue_a_broken_staged_file(repo: Repo) -> None:
    repo.write("src/pairs/a.py", TYPE_ERROR)
    repo.git("add", "-A")
    repo.write("src/pairs/a.py", "x: int = 1\n")
    assert repo.check("fast")[0] == 0
    assert repo.check("staged")[0] == 1


def test_an_unstaged_break_does_not_block_a_good_staged_file(repo: Repo) -> None:
    repo.write("src/pairs/a.py", "x: int = 1\n")
    repo.git("add", "-A")
    repo.write("src/pairs/a.py", TYPE_ERROR)
    assert repo.check("fast")[0] == 1
    status, output = repo.check("staged")
    assert status == 0, output


@pytest.mark.parametrize("name", ["data/es.csv", "research.ipynb"])
def test_data_and_notebooks_may_exist_but_not_be_committed(repo: Repo, name: str) -> None:
    repo.write(name, "{}")
    repo.write("data/scratch.py", "import os; x = {  }")
    repo.git("add", "-A")
    status, output = repo.check("full")
    assert status == 0, output
    repo.git("add", "-f", name)
    status, output = repo.check("staged")
    assert status == 1
    assert output.endswith("FAILED: source rules\n")


def test_content_without_a_check_script_is_named(repo: Repo) -> None:
    repo.git("rm", "-q", "--cached", "tools/check.sh")
    status, output = repo.check("staged")
    assert status != 0
    assert "this content has no tools/check.sh" in output


def test_every_pushed_ref_is_checked_and_deletions_are_skipped(repo: Repo) -> None:
    good = repo.git("rev-parse", "HEAD")
    repo.write("src/pairs/a.py", TYPE_ERROR)
    bad = repo.commit()
    deletion = f"(delete) {NO_COMMIT} refs/heads/old {good}\n"
    assert repo.check("pushed", stdin=deletion) == (0, "")
    refs = [f"refs/heads/{name} {sha} refs/heads/{name} {NO_COMMIT}\n" for name, sha in (("bad", bad), ("good", good))]
    status, output = repo.check("pushed", stdin=deletion + "".join(refs))
    assert status == 1
    assert "check (full): FAILED: types" in output
    assert output.endswith("check (full): OK\n")


def test_the_hooks_check_commits_and_pushes_without_gits_variables(repo: Repo, tmp_path: Path) -> None:
    install = [repo.path / "tools/install_hooks.sh"]
    subprocess.run(install, env=repo.env, check=True, capture_output=True)  # noqa: S603  # a copy of our script
    repo.git("init", "-q", "--bare", str(tmp_path / "remote"))
    repo.write(
        "tests/test_it.py",
        "import os\n\n\ndef test_it() -> None:\n"
        '    assert not {"GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX"} & os.environ.keys()\n',
    )
    good = repo.commit()
    repo.git("push", "-q", str(tmp_path / "remote"), "main")

    repo.write("src/pairs/a.py", TYPE_ERROR)
    with pytest.raises(AssertionError, match="FAILED: types"):
        repo.commit()
    assert repo.git("rev-parse", "HEAD") == good
    repo.git("commit", "-q", "--no-verify", "-m", "Broken")
    with pytest.raises(AssertionError, match="FAILED: types"):
        repo.git("push", "-q", str(tmp_path / "remote"), "main")


def test_the_hooks_check_a_merge_without_conflicts(repo: Repo) -> None:
    # Each side is fine, but together one uses what the other has removed.
    repo.write("src/pairs/a.py", "x: int = 1\n")
    repo.commit()
    repo.git("switch", "-qc", "side")
    repo.write("src/pairs/b.py", "from pairs.a import x\n\nprint(x)\n")
    repo.commit()
    repo.git("switch", "-q", "main")
    repo.write("src/pairs/a.py", "y: int = 1\n")
    repo.commit()
    subprocess.run([repo.path / "tools/install_hooks.sh"], env=repo.env, check=True, capture_output=True)  # noqa: S603  # a copy of our script
    with pytest.raises(AssertionError, match="FAILED: types"):
        repo.git("merge", "-q", "--no-edit", "side")

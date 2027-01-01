#!/bin/bash
# The repo's checks; exit code 0 means green. Usage: tools/check.sh fast|full|staged|pushed|help
#   fast    installed packages, format and lint (ruff), source rules and types (mypy)
#           of the working tree
#   full    fast + unit tests
#   staged  fast on exactly the staged content            (pre-commit, pre-merge-commit)
#   pushed  full on each pushed ref, read from stdin      (pre-push)
#   help    print this text
# Online tests never run here: they need TWS and may place orders. Green says nothing
# about broker behaviour (ADR-0001).
# TEST_TIME_LIMIT=<seconds> is how long one test, or importing them all, may take (default: 30).
set -u
trap 'exit 1' HUP INT TERM

stage="${1:-}"
case "$stage" in
    fast|full|staged|pushed) ;;
    help) sed -n '2,/^set -u/s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; exit ;;
    *) echo "usage: tools/check.sh fast|full|staged|pushed|help" >&2; exit 2 ;;
esac

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 2

# A linked worktree without a .venv uses the main worktree's.
venv="$PWD/.venv"
if [ ! -x "$venv/bin/python" ]; then
    venv="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)")/.venv"
fi
if [ ! -x "$venv/bin/python" ]; then
    echo "check: no .venv in this or the main worktree; run 'uv sync'" >&2
    exit 2
fi

# check_tree <tree> <fast|full>: run that tree's own check.sh in a temporary checkout.
# The parentheses make it a subshell, so its trap removes the checkout however it ends.
check_tree() (
    checkout="$(mktemp -d "${TMPDIR:-/tmp}/pairs-check.XXXXXX")" || exit 2
    trap 'rm -rf "$checkout"' EXIT
    trap 'exit 1' HUP INT TERM
    export GIT_INDEX_FILE="$checkout/index"
    git read-tree "$1" \
        && git checkout-index --all --prefix="$checkout/repo/" \
        && ln -s "$venv" "$checkout/repo/.venv" || exit 2
    if [ ! -x "$checkout/repo/tools/check.sh" ]; then
        echo "check: this content has no tools/check.sh; merge main into it first" >&2
        exit 2
    fi
    # Git exports GIT_DIR and others to its hooks; the checks must not see them.
    unset $(git rev-parse --local-env-vars)
    "$checkout/repo/tools/check.sh" "$2" </dev/null
)

if [ "$stage" = staged ]; then
    tree="$(git write-tree)" || exit 2
    check_tree "$tree" fast
    exit
fi

if [ "$stage" = pushed ]; then
    status=0
    while read -r ref sha _; do
        case "$sha" in *[!0]*) ;; *) continue ;; esac  # all zeros: a deletion
        echo "check: $ref ($sha)"
        check_tree "$sha^{tree}" full || status=1
    done
    exit "$status"
fi

# pairs is installed in editable mode: without this, every tree would import the
# main worktree's code.
export PYTHONPATH="$PWD/src"

unset PYTEST_ADDOPTS  # could deselect tests

failed=""
run() {
    local name="$1"
    shift
    echo "==> $name"
    "$venv/bin/python" "$@" || failed="$failed${failed:+, }$name"
}

run "environment" tools/check_environment.py
if [ -z "$failed" ]; then  # with the wrong packages the other results mean nothing
    run "format" -m ruff format --check --no-cache --config pyproject.toml .
    run "lint" -m ruff check --no-cache --config pyproject.toml .
    # Before mypy: in a temporary checkout, every file counts as tracked, and mypy's cache is large.
    run "source rules" tools/check_source_rules.py
    run "types" tools/run_mypy.py --config-file pyproject.toml
    if [ "$stage" = full ]; then
        run "unit tests" tools/run_tests.py
    fi
fi

if [ -n "$failed" ]; then
    echo "check ($stage): FAILED: $failed" >&2
    exit 1
fi
echo "check ($stage): OK"

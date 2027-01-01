#!/bin/bash
# Enable the tracked git hooks for this clone and its worktrees (run once).
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")/.."
git config --local core.hooksPath .githooks
echo "Git hooks enabled: core.hooksPath=$(git config --local core.hooksPath)"

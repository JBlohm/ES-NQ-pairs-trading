"""Run the offline tests in a process group of their own, and stop whatever they leave running.

TEST_TIME_LIMIT=<seconds> limits each test, and also the time until the first one starts, so that a
test file that hangs when it is imported is stopped too. The traceback names the culprit."""

import contextlib
import faulthandler
import os
import signal
import subprocess
import sys

import pytest

LIMIT = float(os.environ.get("TEST_TIME_LIMIT", "30"))


def _run_pytest() -> int:
    # pytest captures stderr while it imports the tests, so the traceback needs a copy of it.
    # pytest's own limit replaces this one when the first test starts.
    faulthandler.dump_traceback_later(LIMIT, exit=True, file=os.dup(2))
    limits = ["-o", f"faulthandler_timeout={LIMIT}", "-o", "faulthandler_exit_on_timeout=true"]
    return int(pytest.main(["-q", "-m", "not online", *limits]))


def _run_in_own_group() -> int:
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda *_: sys.exit(1))
    child = subprocess.Popen([sys.executable, __file__, "--in-own-group"], process_group=0)  # noqa: S603  # ourselves
    try:
        return child.wait()
    finally:
        # No such group: nothing is left. macOS reports the same as a PermissionError.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(child.pid, signal.SIGKILL)


if __name__ == "__main__":
    sys.exit(1 if (_run_pytest() if "--in-own-group" in sys.argv else _run_in_own_group()) else 0)

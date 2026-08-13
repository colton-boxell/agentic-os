"""test_proc_isolation.py — regression test for the "stuck forever" bug.

subprocess.run(..., timeout=N) only kills the ONE process it started. If
that process spawns its own child and then gets killed on timeout, the
grandchild is silently orphaned and keeps running unbounded — this is how
a single hung `hermes chat` (or `claude -p`) tool-call turns into a process
that never stops. run_isolated() must kill the whole process group so
nothing outlives the timeout.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from proc_isolation import ProcTimeout, run_isolated  # noqa: E402

_GRANDCHILD_SCRIPT = (
    "import subprocess, sys, time;"
    "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']);"
    "print(p.pid, flush=True);"
    "time.sleep(30)"
)


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_timeout_kills_grandchild_not_just_direct_child():
    grandchild_pid = None
    try:
        run_isolated([sys.executable, "-c", _GRANDCHILD_SCRIPT], timeout=1)
        assert False, "expected ProcTimeout"
    except ProcTimeout:
        pass
    # We didn't capture stdout on timeout (proc.communicate() after kill
    # drains it but run_isolated doesn't return partial output), so instead
    # verify indirectly: no python process running our sentinel sleep(30)
    # command should remain after the timeout fires.
    time.sleep(0.5)
    out = os.popen("ps -eo pid,cmd").read()
    assert "time.sleep(30)" not in out, (
        "a grandchild process outlived the timeout — run_isolated failed "
        "to kill the whole process group:\n" + out
    )


def test_normal_completion_returns_output():
    rc, out, err = run_isolated(
        [sys.executable, "-c", "print('hello')"], timeout=5
    )
    assert rc == 0
    assert out.strip() == "hello"


def test_nonzero_exit_is_returned_not_raised():
    rc, out, err = run_isolated(
        [sys.executable, "-c", "import sys; sys.exit(3)"], timeout=5
    )
    assert rc == 3

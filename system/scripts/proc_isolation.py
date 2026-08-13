"""proc_isolation.py — subprocess timeout that actually bounds the whole tree.

``subprocess.run(..., timeout=N)`` (and ``Popen.communicate(timeout=N)``)
only ever kill the ONE process they started. If that process has itself
spawned children — a tool call, an MCP server, a shell command run by an
LLM agent — and gets killed mid-call, those children are orphaned
(reparented to PID 1) and keep running, completely unbounded by the
timeout that was supposed to stop them. That's how a single hung `hermes
chat` or `claude -p` invocation turns into a process that's "stuck
forever": the parent dies on schedule, its children don't.

``run_isolated()`` closes that gap by starting the child in its own
process group (``start_new_session=True``) and, on timeout, killing the
WHOLE group with SIGKILL instead of just the one PID. Use this instead of
``subprocess.run(..., timeout=...)`` for any command that might itself
spawn subprocesses (LLM CLIs with tool use, browser automation, etc.).
"""
import os
import signal
import subprocess


class ProcTimeout(Exception):
    """Raised in place of subprocess.TimeoutExpired.

    By the time this is raised, the entire process group has already been
    killed — no descendant process is left running.
    """


def run_isolated(argv, *, timeout, cwd=None, env=None):
    """Like ``subprocess.run(argv, capture_output=True, text=True,
    timeout=timeout)``, but guarantees no descendant process outlives the
    timeout.

    Returns ``(returncode, stdout, stderr)``. Raises ``ProcTimeout`` on
    timeout instead of ``subprocess.TimeoutExpired``.
    """
    proc = subprocess.Popen(
        argv, cwd=cwd, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True,  # own process group -> we can kill the tree
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
        return proc.returncode, stdout, stderr
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass  # already gone
        proc.communicate()  # drain pipes so fds don't leak; content unused
        raise ProcTimeout(f"timed out after {timeout}s") from None

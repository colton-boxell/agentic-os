import subprocess, sys, os
SCRIPT = os.path.join(os.path.dirname(__file__), "..", "hermes_lite.py")


def _argv_for(tier_args):
    # Dry-run mode prints the argv it WOULD run instead of calling hermes.
    out = subprocess.run(
        [sys.executable, SCRIPT, "-q", "hi", "--print-argv", *tier_args],
        capture_output=True, text=True,
    )
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def test_standard_tier_has_no_model_override():
    argv = _argv_for(["--tier", "standard"])
    assert "os-precision" not in argv
    assert "-m" not in argv.split()


def test_precision_tier_adds_model_override():
    argv = _argv_for(["--tier", "precision"])
    assert "-m os-precision" in argv

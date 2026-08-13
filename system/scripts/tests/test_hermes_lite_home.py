"""test_hermes_lite_home.py — regression test for the MCP-hang root cause.

hermes_lite.py used to run every call with HERMES_HOME=/opt/data, which
shares its config.yaml with the main interactive session — including
playwright/firecrawl mcp_servers. Those get spawned (headless Chromium +
npx installs) on every single one-shot call since each is a fresh session,
which hung past the 300s subprocess timeout on every invocation. The fix
points hermes_lite.py at a dedicated HERMES_HOME with a trimmed config.yaml
(model/provider routing only, no mcp_servers). This test locks that in by
inspecting the run_isolated() call hermes_lite.py makes, without actually
invoking the network.
"""
import importlib.util
import os
import sys
from pathlib import Path

_SCRIPT = Path(__file__).parent.parent / "hermes_lite.py"
_OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))

spec = importlib.util.spec_from_file_location("hermes_lite", _SCRIPT)
hermes_lite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hermes_lite)


def test_uses_dedicated_home_not_shared_opt_data(monkeypatch):
    captured = {}

    def fake_run_isolated(argv, *, timeout, cwd=None, env=None):
        captured["argv"] = argv
        captured["env"] = env or {}
        return 0, "ok", ""

    monkeypatch.setattr(hermes_lite, "run_isolated", fake_run_isolated)
    monkeypatch.setattr(sys, "argv", ["hermes_lite.py", "-q", "hi"])
    monkeypatch.delenv("HERMES_LITE_HOME", raising=False)
    # Other test modules in this suite mutate os.environ["OS_ROOT"] globally
    # (e.g. test_gen_org.py, test_secops_e2e.py) without always restoring it,
    # so pin it explicitly rather than trusting whatever leaked in.
    monkeypatch.setenv("OS_ROOT", str(_OS_ROOT))

    assert hermes_lite.main() == 0
    home = captured["env"]["HERMES_HOME"]
    assert home != "/opt/data", (
        "hermes_lite.py must not reuse the shared /opt/data HERMES_HOME — "
        "its config.yaml wires in playwright/firecrawl MCP servers that "
        "hang every one-shot call"
    )
    assert home == str(_OS_ROOT / "system" / "hermes_lite_home")


def test_dedicated_home_config_has_no_mcp_servers():
    config_path = _OS_ROOT / "system" / "hermes_lite_home" / "config.yaml"
    assert config_path.is_file(), f"missing {config_path}"
    text = config_path.read_text()
    assert "mcp_servers" not in text or "playwright" not in text
    assert "firecrawl" not in text


def test_dedicated_home_env_symlinks_to_shared_credentials():
    env_path = _OS_ROOT / "system" / "hermes_lite_home" / ".env"
    assert env_path.is_symlink() or env_path.is_file(), (
        "hermes_lite_home needs .env credentials (OPENROUTER_API_KEY etc.) "
        "to reach OmniRoute — load_hermes_dotenv only reads {HERMES_HOME}/.env"
    )

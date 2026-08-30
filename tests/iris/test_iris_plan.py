import os, sys, tempfile, json, time, pathlib, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "system", "scripts"))
import iris_plan

def _mk(root, rel, content="x", mtime=None):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return str(p)

def test_audit_project_reports_facts():
    with tempfile.TemporaryDirectory() as root:
        # project with PROJECT.yaml + GOALS + fresh output + executable script
        _mk(root, "workspace/demo/PROJECT.yaml", "name: demo")
        _mk(root, "workspace/demo/GOALS.md", "# goal")
        script = _mk(root, "workspace/scripts/demo.sh", "#!/bin/bash\n")
        os.chmod(script, 0o755)
        _mk(root, "data/demo/out.txt", "fresh", mtime=time.time())
        _mk(root, "system/logs/demo.agent.log", "run: success\n")
        manifest = {"agents": {"demo.agent": {
            "project": "demo",
            "automation": {"script": script, "schedule": "0 8 * * *"},
            "output_dir": os.path.join(root, "data/demo"),
            "log": os.path.join(root, "system/logs/demo.agent.log"),
        }}}
        a = iris_plan.audit_project(root, "demo", manifest)
        assert a["project_yaml"] is True
        assert a["goals_present"] is True
        assert a["todo_present"] is False
        ag = a["agents"]["demo.agent"]
        assert ag["script_executable"] is True
        assert ag["scheduled"] is True
        assert ag["output_fresh"] is True
        assert ag["log_recent_success"] is True
        print("test_audit_project_reports_facts PASS")

def test_layer_is_stale():
    with tempfile.TemporaryDirectory() as root:
        goals = _mk(root, "GOALS.md", "# g", mtime=1000)
        # No TODO -> stale
        assert iris_plan.layer_is_stale(goals, os.path.join(root, "TODO.md"), False) is True
        # TODO newer than GOALS, no structural change -> not stale
        todo = _mk(root, "TODO.md", "# t", mtime=2000)
        assert iris_plan.layer_is_stale(goals, todo, False) is False
        # structural change forces stale
        assert iris_plan.layer_is_stale(goals, todo, True) is True
        # GOALS newer than TODO -> stale
        os.utime(goals, (3000, 3000))
        assert iris_plan.layer_is_stale(goals, todo, False) is True
        print("test_layer_is_stale PASS")

def test_locked_roundtrip():
    text = ("intro\n<!-- human-locked -->\nP1 ranking do not touch\n"
            "<!-- /human-locked -->\ntail\n")
    stripped, blocks = iris_plan.extract_locked(text)
    assert "P1 ranking" not in stripped
    assert "<<<HUMAN_LOCKED_BLOCK_0>>>" in stripped
    assert len(blocks) == 1
    # LLM keeps sentinel -> exact restore
    restored = iris_plan.restore_locked(stripped, blocks)
    assert "P1 ranking do not touch" in restored
    assert "<<<HUMAN_LOCKED_BLOCK_0>>>" not in restored
    print("test_locked_roundtrip PASS")

def test_locked_restore_when_llm_drops_sentinel():
    _, blocks = iris_plan.extract_locked(
        "a\n<!-- human-locked -->\nkeep me\n<!-- /human-locked -->\n")
    generated = "brand new todo with no sentinel\n"
    restored = iris_plan.restore_locked(generated, blocks)
    assert "keep me" in restored
    assert "Human-locked (restored)" in restored
    print("test_locked_restore_when_llm_drops_sentinel PASS")

def test_prompt_contains_facts_and_rules():
    audit = {"project": "demo", "project_yaml": True, "goals_present": True,
             "todo_present": False,
             "agents": {"demo.agent": {"script_path": "/s.sh",
                        "script_executable": False, "scheduled": False,
                        "output_dir": "/d", "output_fresh": False,
                        "log_recent_success": False, "soul_present": True,
                        "memory_present": True}}}
    p = iris_plan.build_project_prompt("demo", "reach autonomy", "old todo", audit)
    assert "demo.agent" in p
    assert "script_executable" in p or "executable" in p
    assert "human-locked" in p.lower() or "HUMAN_LOCKED" in p
    assert "reach autonomy" in p
    print("test_prompt_contains_facts_and_rules PASS")

def test_write_todo_snapshots_and_writes(tmp_is_git=True):
    with tempfile.TemporaryDirectory() as root:
        subprocess.run(["git", "-C", root, "init", "-q"], check=True)
        subprocess.run(["git", "-C", root, "config", "user.email", "t@t"], check=True)
        subprocess.run(["git", "-C", root, "config", "user.name", "t"], check=True)
        _mk(root, "docs/TODO.md", "original\n")
        subprocess.run(["git", "-C", root, "add", "-A"], check=True)
        subprocess.run(["git", "-C", root, "commit", "-q", "-m", "init"], check=True)
        # mutate uncommitted, then write_todo must snapshot before overwrite
        (pathlib.Path(root) / "docs/TODO.md").write_text("uncommitted change\n")
        iris_plan.write_todo(root, "docs/TODO.md", "brand new\n", "global")
        assert (pathlib.Path(root) / "docs/TODO.md").read_text() == "brand new\n"
        log = subprocess.run(["git", "-C", root, "log", "--oneline"],
                             capture_output=True, text=True).stdout
        assert "snapshot" in log  # pre-write state was committed
        print("test_write_todo_snapshots_and_writes PASS")

def test_write_todo_refuses_overwrite_when_snapshot_fails():
    with tempfile.TemporaryDirectory() as root:  # NOT a git repo
        target = pathlib.Path(root) / "docs/TODO.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("precious original\n")
        raised = False
        try:
            iris_plan.write_todo(root, "docs/TODO.md", "overwrite\n", "global")
        except RuntimeError:
            raised = True
        assert raised, "expected RuntimeError when snapshot cannot commit"
        assert target.read_text() == "precious original\n", "file must be untouched"
        print("test_write_todo_refuses_overwrite_when_snapshot_fails PASS")


def test_discover_projects_excludes_reserved():
    with tempfile.TemporaryDirectory() as root:
        _mk(root, "workspace/alpha/PROJECT.yaml", "name: alpha")
        _mk(root, "workspace/scripts/PROJECT.yaml", "name: scripts")  # excluded
        _mk(root, "workspace/beta/README.md", "x")  # no PROJECT.yaml
        got = sorted(iris_plan.discover_projects(root))
        assert got == ["alpha"], got
        print("test_discover_projects_excludes_reserved PASS")


def test_main_zero_arg_is_all():
    ns = iris_plan.parse_args([])
    assert ns.all is True and ns.project is None and ns.glob is False
    ns2 = iris_plan.parse_args(["--global"])
    assert ns2.glob is True and ns2.all is False
    ns3 = iris_plan.parse_args(["trading"])
    assert ns3.project == "trading" and ns3.all is False
    print("test_main_zero_arg_is_all PASS")


def test_plan_project_flags_undefined_goal():
    with tempfile.TemporaryDirectory() as root:
        _mk(root, "workspace/demo/PROJECT.yaml", "name: demo")  # no GOALS.md
        r = iris_plan.plan_project(root, "demo", {"agents": {}}, "m:free",
                                   dry_run=True, force=False)
        assert r == "undefined", r
        print("test_plan_project_flags_undefined_goal PASS")

def test_global_is_stale_gates_on_change():
    with tempfile.TemporaryDirectory() as root:
        _mk(root, "GOALS.md", "# g", mtime=1000)
        _mk(root, "docs/TODO.md", "# t", mtime=2000)
        m = {"agents": {}}
        assert iris_plan.global_is_stale(root, m, False) is False   # nothing newer
        assert iris_plan.global_is_stale(root, m, True) is True     # force
        os.utime(pathlib.Path(root)/"GOALS.md", (3000, 3000))
        assert iris_plan.global_is_stale(root, m, False) is True    # goals newer
        os.utime(pathlib.Path(root)/"GOALS.md", (1000, 1000))
        _mk(root, "workspace/demo/PROJECT.yaml", "name: demo")
        _mk(root, "workspace/demo/TODO.md", "# p", mtime=5000)
        assert iris_plan.global_is_stale(root, m, False) is True    # a project TODO newer
        print("test_global_is_stale_gates_on_change PASS")

def test_restore_locked_replaces_sentinel_once():
    _, blocks = iris_plan.extract_locked(
        "x\n<!-- human-locked -->\nkeep me once\n<!-- /human-locked -->\n")
    dup = "<<<HUMAN_LOCKED_BLOCK_0>>>\n<<<HUMAN_LOCKED_BLOCK_0>>>\n"
    out = iris_plan.restore_locked(dup, blocks)
    assert out.count("keep me once") == 1, out
    assert "<<<HUMAN_LOCKED_BLOCK_0>>>" not in out, out
    print("test_restore_locked_replaces_sentinel_once PASS")

def test_restore_locked_strips_hallucinated_sentinel():
    # No real locked blocks exist (blocks=[]) but the model hallucinated a
    # sentinel-shaped line anyway — restore_locked's loop never runs for an
    # empty blocks list, so without an explicit strip this leaks the raw
    # placeholder token straight into the published doc.
    generated = "# TODO\n\nsome text\n<<<HUMAN_LOCKED_BLOCK_1>>>\nmore text\n"
    out = iris_plan.restore_locked(generated, [])
    assert "HUMAN_LOCKED_BLOCK" not in out, out
    assert "some text" in out and "more text" in out
    print("test_restore_locked_strips_hallucinated_sentinel PASS")

def test_agent_intake_block_is_actually_protected():
    # Reproduces the exact sentinel shape proposals.mjs's insertAgentIntakeLine
    # (Fix 1) produces: a bare <!-- human-locked --> block Iris's LOCKED_RE
    # actually matches, with the agent-intake label as an inner marker line
    # (not on the delimiter itself, which is what broke the old format).
    md = (
        "## P1\n\n"
        "<!-- human-locked -->\n"
        "<!-- agentic-os:agent-intake -->\n"
        "- [ ] some task *(from executive.orchestrator, 2026-07-23)*\n"
        "<!-- /human-locked -->\n"
    )
    stripped, blocks = iris_plan.extract_locked(md)
    # This is the assertion a round-trip-only check would miss: a block must
    # actually be found, not silently zero (Critical #1/#2's failure mode).
    assert len(blocks) == 1, f"expected exactly 1 locked block, got {len(blocks)}"
    block_text = blocks[0]
    assert "agentic-os:agent-intake" in block_text
    assert "some task *(from executive.orchestrator, 2026-07-23)*" in block_text
    # Secondary check: round-trip is still valid, in addition to (not instead
    # of) the block-count assertion above.
    restored = iris_plan.restore_locked(stripped, blocks)
    assert restored == md
    print("test_agent_intake_block_is_actually_protected PASS")

def test_call_hermes_rejects_swallowed_failure(monkeypatch):
    # Hermes reports exhausted retries as a normal exit-0 final_response
    # instead of a nonzero exit code — call_hermes must not treat that text
    # as valid TODO content just because the process "succeeded".
    class FakeProc:
        returncode = 0
        stdout = "API call failed after 3 retries: HTTP 429: All credentials cooling down"
        stderr = ""
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: FakeProc())
    try:
        iris_plan.call_hermes("prompt", "model")
        assert False, "expected RuntimeError"
    except RuntimeError as e:
        assert "swallowed failure" in str(e), e
    print("test_call_hermes_rejects_swallowed_failure PASS")

def test_call_hermes_accepts_markdown(monkeypatch):
    class FakeProc:
        returncode = 0
        stdout = "# demo — TODO\n\n- [ ] real item\n"
        stderr = ""
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: FakeProc())
    out = iris_plan.call_hermes("prompt", "model")
    assert out.startswith("# demo"), out
    print("test_call_hermes_accepts_markdown PASS")

if __name__ == "__main__":
    test_audit_project_reports_facts()
    test_layer_is_stale()
    test_locked_roundtrip()
    test_locked_restore_when_llm_drops_sentinel()
    test_prompt_contains_facts_and_rules()
    test_write_todo_snapshots_and_writes()
    test_write_todo_refuses_overwrite_when_snapshot_fails()
    test_discover_projects_excludes_reserved()
    test_main_zero_arg_is_all()
    test_plan_project_flags_undefined_goal()
    test_global_is_stale_gates_on_change()
    test_restore_locked_replaces_sentinel_once()
    test_restore_locked_strips_hallucinated_sentinel()
    test_agent_intake_block_is_actually_protected()
    print("ALL PASS")

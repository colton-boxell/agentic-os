import os, sys, tempfile, json, time, pathlib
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

if __name__ == "__main__":
    test_audit_project_reports_facts()
    test_layer_is_stale()
    test_locked_roundtrip()
    test_locked_restore_when_llm_drops_sentinel()
    print("ALL PASS")

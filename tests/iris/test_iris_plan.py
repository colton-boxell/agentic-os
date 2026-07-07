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

if __name__ == "__main__":
    test_audit_project_reports_facts()
    print("ALL PASS")

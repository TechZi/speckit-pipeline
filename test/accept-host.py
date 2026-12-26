"""Check a reviewed, disposable CLI delivery from the README acceptance scenario."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser()
parser.add_argument("host", choices=["codex", "qoder", "agy"])
parser.add_argument("project", type=Path)
args = parser.parse_args()
root = args.project.resolve()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from run import Run, SCHEMA, check_schema, feature_dir

feature = feature_dir(root)
run = Run(root, feature)
state = run.state
check_schema(state, SCHEMA)
assert state["lastTool"] == args.host == state["definition"]["host"]
assert state["status"] == "completed" and not state["planningOnly"]
assert state["nextStage"] == "none" and not state["blockers"]
assert state["convergence"]["lastOutcome"] == "converged"
assert all(e["host"] == args.host for e in state["evidence"])
assert run.current_proof() and state["delivery"]["snapshot"] == run.fingerprint()
rows = run.inputs("converge")
assert sorted(rows) == state["delivery"]["tasks"]
assert all(row["done"] for row in rows.values())
assert {"specify", "plan", "tasks", "analyze", "implement", "verify", "converge"} <= set(state["completedStages"])
assert all(event.split()[2] == args.host for event in (feature / ".speckit-pipeline-log.md").read_text().splitlines() if event.startswith("- "))
assert (root / "name_check.py").is_file()
suite = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover"], cwd=root,
                       capture_output=True, text=True, timeout=30, check=True)
assert "Ran 0 tests" not in suite.stderr
print(suite.stderr.strip())
subprocess.run([sys.executable, "-B", "-c", """
from name_check import valid_name
for n in range(75):
    for char in (' ', 'a', '😀', '界', '\\u0301'):
        assert valid_name(char * n) is (1 <= n <= 50)
for value in (None, 1, False, [], {}, b'a'):
    assert valid_name(value) is False
"""], cwd=root, check=True, timeout=30)
assert run.current_proof()
print(json.dumps({"host": args.host, "checks": 381, "feature": state["feature"],
                  "passes": state["convergence"]["passes"], "status": state["status"]}))

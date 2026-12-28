"""Exercise real local commands in disposable projects. Stage content is fixture data."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin/speckit-pipeline"
ENV = os.environ.copy()
ENV.pop("SPECIFY_FEATURE_DIRECTORY", None)
ENV.pop("SPECIFY_FEATURE_NO_PERSIST", None)


def write(path, body):
    path.write_text(body + "\n", encoding="utf-8")


def delivery(root, host, integration):
    def command(*args, success=True):
        proc = subprocess.run(args, cwd=root, env=ENV, capture_output=True, text=True)
        assert (proc.returncode == 0) == success, (args, proc.stdout[-500:], proc.stderr[-500:])
        return proc.stdout

    def run(*args, success=True):
        return command(sys.executable, "-B", ".specify/pipeline/run.py", *args, success=success)

    def state():
        return json.loads(state_file.read_text(encoding="utf-8"))

    def stage(name, outcome="passed", note="", success=True):
        run("advance", name, outcome, note, success=success)

    command("specify", "init", "--here", "--integration", integration, "--script", "sh",
            "--ignore-agent-tools", "--non-interactive")
    command("git", "init", "-q")
    command(CLI, "install", "--tool", host)
    feature = root / "docs/名字 validation"
    feature.mkdir(parents=True)
    pointer = root / ".specify/feature.json"
    write(pointer, json.dumps({"feature_directory": "docs/名字 validation"}))
    state_file = feature / ".speckit-pipeline-state.json"
    write(feature / "spec.md", "# FR-1 Only strings of length 1 through 50 are valid")
    command(CLI, "doctor")
    run("start", host)
    assert state()["definition"]["resolution"] == "artifact"
    assert "command:speckit.implement" in state()["definition"]["layers"]
    run("start", host, success=False)
    stage("implement", success=False)
    stage("clarify", "skipped", "explicit bounds")
    stage("plan", success=False)
    write(feature / "plan.md", "# Pure Python function with unittest")
    write(feature / "data-model.md", "User.name: str length 1..50")
    stage("plan")
    stage("checklist", "skipped", "small local feature")
    tasks = feature / "tasks.md"
    write(tasks, "## Phase 1: Implementation\n~~~md\n## Phase 99: Example\n~~~\n- [ ] T001 Implement User.name (data-model.md)")
    contract = feature / "contracts" / "public.json"
    contract.parent.mkdir()
    write(contract, "{}")
    stage("tasks")
    stage("analyze", "blocked", "review required")
    run("resume", host)
    stage("analyze", "passed", "no approval yet", success=False)
    run("resolve", "fixture review completed")
    stage("analyze", "passed", " OK ", success=False)
    findings = "FR-1 -> User.name -> T001 -> test_name.py"
    plan = feature / "plan.md"
    write(plan, "Design-Input: ../shared.yaml")
    write(feature.parent / "shared.yaml", "{}")
    stage("analyze", "passed", findings, success=False)
    body = ("# Pure Python function with unittest\n"
            "This feature MUST implement [Required contract](schema.proto) and [limits](API contract.yaml).\n"
            "Context [notes](missing.md)\n~~~md\nDesign-Input: example.yaml\n~~~")
    write(plan, body)
    findings += "\nBackground: missing.md"
    dependencies = ("API contract.yaml", "schema.proto")
    for name in dependencies:
        write(feature / name, "v1")
    before = state_file.read_bytes()
    stage("analyze", "passed", findings, success=False)
    write(plan, body + "\nDesign-Input: schema.proto")
    stage("analyze", "passed", findings, success=False)
    write(plan, body + "\n    Design-Input: schema.proto\n\tDesign-Input: API contract.yaml")
    stage("analyze", "passed", "ordinary note without classification", success=False)
    stage("analyze", "passed", "OK\nBackground: missing.md", success=False)
    assert state_file.read_bytes() == before
    stage("analyze", "passed", findings)
    assert not {"example.yaml", "missing.md"} & state()["analyzed"].keys()
    write(feature / "schema.proto", "v2")
    run("resume", host)
    assert state()["nextStage"] == "analyze"
    write(feature / "schema.proto", "v1")
    stage("analyze", "passed", findings)
    run("resume", host)
    assert state()["nextStage"] == "implement" and state()["analysis"] == findings
    write(state_file, json.dumps(dict(state(), analysis="ok")))
    run("resume", host)
    assert state()["nextStage"] == "analyze"
    stage("analyze", "passed", findings)
    before = state_file.read_bytes()
    assert json.loads(run("inspect"))["stage"] == "implement"
    run("inspect", "--current", success=False)
    for name in dependencies:
        write(feature / name, "v2")
        run("inspect", success=False)
        write(feature / name, "v1")
    assert state_file.read_bytes() == before
    write(contract, '{"limit":50}')
    run("inspect", success=False)
    run("resume", host)
    assert state()["nextStage"] == "analyze"
    stage("analyze", "passed", findings)
    original = tasks.read_text()
    write(tasks, original.rstrip() + " (changed constraint)")
    run("resume", host)
    assert state()["nextStage"] == "analyze"
    tasks.write_text(original)
    stage("analyze", "passed", findings)
    stage("implement", success=False)
    tasks.write_text(original.replace("[ ]", "[x]"))
    source = root / "name_check.py"
    write(source, "def valid_name(value): return True")
    write(root / "test_name.py", """import unittest
from name_check import valid_name
class TestName(unittest.TestCase):
    def test_bounds(self):
        for size in (0, 1, 50, 51):
            self.assertEqual(valid_name('名' * size), 1 <= size <= 50)""")
    stage("implement")
    stage("verify", success=False)
    verify = ["verify", sys.executable, "-B", "-m", "unittest", "discover", ":::",
              sys.executable, "-B", "-c", "from name_check import valid_name; assert valid_name(' ')"]
    run(*verify, success=False)
    assert state()["evidence"][-1]["commands"][0]["exitCode"] != 0
    stage("converge", "converged", "cannot skip verification", success=False)
    assert state()["nextStage"] == "implement" and state()["verificationStatus"] == "failed"
    write(source, "def valid_name(value): return 1 <= len(value) <= 50")
    stage("implement")
    run("verify", sys.executable, "-c", "open('changed.py', 'w').close()", success=False)
    assert state()["verificationStatus"] == "failed"
    assert state()["evidence"][-1]["before"] != state()["evidence"][-1]["snapshot"]
    stage("implement")
    run(*verify)
    assert len(state()["evidence"][-1]["commands"]) == 2
    original = tasks.read_bytes()
    tasks.write_bytes(original + b"\n- [ ] T099 arbitrary\n")
    stage("converge", "tasks_appended", "no phase", success=False)
    tasks.write_bytes(original + b"\n## Phase 2: Convergence\n\n- [ ] T099 Reject None per FR-1 (partial)\n")
    stage("converge", "tasks_appended", "wrong id", success=False)
    tasks.write_bytes(original + b"\n## Phase 2: Convergence\n\n- [ ] T002 Reject None per FR-1 (partial)\n")
    stage("converge", "converged", "false positive", success=False)
    appended = tasks.read_bytes()
    tasks.write_bytes(appended.replace(b"Phase 2: Convergence", b"Phase 4: Convergence"))
    stage("converge", "tasks_appended", "wrong phase", success=False)
    tasks.write_bytes(appended.replace(b" per FR-1 (partial)", b""))
    stage("converge", "tasks_appended", "missing source", success=False)
    tasks.write_bytes(appended.replace(b"Reject None per FR-1", b"per X"))
    stage("converge", "tasks_appended", "no task description", success=False)
    for invalid in (b"Update parser to validate input (partial)", b"Reject None per FR-1 (whatever)",
                    b"Reject None per (missing)", "Reject None per FR-1 (partial）".encode()):
        tasks.write_bytes(appended.replace(b"Reject None per FR-1 (partial)", invalid))
        stage("converge", "tasks_appended", "invalid reference or gap", success=False)
    tasks.write_bytes(b"# changed heading\n" + appended)
    stage("converge", "tasks_appended", "rewritten prefix", success=False)
    tasks.write_bytes(appended + b"\n## Dependency change")
    stage("converge", "tasks_appended", "new dependency", success=False)
    tasks.write_bytes(appended)
    write(contract, "{}")
    stage("converge", "tasks_appended", "changed contract", success=False)
    write(contract, '{"limit":50}')
    stage("converge", "tasks_appended", "missing None handling")
    assert state()["nextStage"] == "implement"
    write(source, "def valid_name(value): return isinstance(value, str) and 1 <= len(value) <= 50")
    write(root / "test_none.py", """import unittest
from name_check import valid_name
class TestNone(unittest.TestCase):
    def test_none(self): self.assertFalse(valid_name(None))""")
    write(tasks, tasks.read_text().replace("[ ]", "[x]").rstrip())
    stage("implement")
    run(*verify)
    write(source, source.read_text() + "# edit after verification")
    stage("converge", "converged", "stale", success=False)
    run("resume", host)
    assert state()["nextStage"] == "verify"
    run(*verify)
    clean = tasks.read_bytes()
    stage("converge", "converged", "T001 bounds and T002 None tests passed")
    assert tasks.read_bytes() == clean
    done = state()
    assert done["lastTool"] == host and done["status"] == "completed"
    assert done["delivery"]["tasks"] == ["T001", "T002"]
    assert done["convergence"]["tasksAppended"] == 1
    assert done["verificationStatus"] == "passed"
    run("resume", host)
    assert state()["nextStage"] == "none"
    write(state_file, json.dumps(dict(done, schemaVersion="0.5.0")))
    before = state_file.read_bytes()
    run("resume", host, success=False)
    run("inspect", success=False)
    assert state_file.read_bytes() == before
    write(state_file, json.dumps(dict(done, verificationStatus="failed")))
    run("resume", host)
    assert state()["nextStage"] == "verify"
    write(state_file, json.dumps(done))
    write(source, source.read_text() + "# post-completion change")
    run("resume", host)
    assert state()["nextStage"] == "verify" and "delivery" not in state()
    run(*verify)
    tasks.write_bytes(tasks.read_bytes() + b"\n## Phase 3: Convergence\n\n- [ ] T003 Reject None per FR-1 (partial)\n")
    stage("converge", "tasks_appended", "duplicate gap", success=False)
    assert state()["status"] == "paused"
    old = dict(done, schemaVersion="0.4.0", custom="preserved")
    for field in ("definition", "evidence", "delivery", "analyzed"):
        old.pop(field)
    write(state_file, json.dumps(old))
    run("resume", host)
    assert state()["custom"] == "preserved" and state()["nextStage"] == "analyze"
    write(state_file, json.dumps(done))
    plan = feature / "plan.md"
    plan.rename(feature / "plan.bak")
    run("resume", host)
    assert state()["nextStage"] == "plan" and state()["status"] == "paused"
    (feature / "plan.bak").rename(plan)
    write(state_file, json.dumps(done))
    stage_file = root / (".qoder" if host == "qoder" else ".agents") / "skills/speckit-plan/SKILL.md"
    write(stage_file, stage_file.read_text() + "Project-specific addition")
    run("resume", host)
    assert state()["previousDefinitions"] and state()["nextStage"] == "analyze"
    ENV["SPECIFY_FEATURE_DIRECTORY"] = "../outside"
    run("resume", host, success=False)
    ENV.pop("SPECIFY_FEATURE_DIRECTORY")
    assert json.loads(pointer.read_text())["feature_directory"] == "docs/名字 validation"
    second = root / "specs/002-planning"
    second.mkdir(parents=True)
    ENV["SPECIFY_FEATURE_DIRECTORY"] = "specs/002-planning"
    state_file = second / ".speckit-pipeline-state.json"
    for name in ("spec.md", "plan.md", "tasks.md", *dependencies):
        write(second / name, (feature / name).read_text())
    run("start", host, "--planning")
    stage("clarify", "skipped", "clear")
    stage("plan")
    stage("checklist", "skipped", "optional")
    stage("tasks")
    stage("analyze", "passed", findings)
    assert state()["status"] == "completed" and not state()["evidence"]
    run("verify", "false", success=False)
    run("resume", host, "--full")
    assert state()["nextStage"] == "analyze"
    ENV.pop("SPECIFY_FEATURE_DIRECTORY")
    assert json.loads(pointer.read_text())["feature_directory"] == "docs/名字 validation"
    print("PASS delivery fixture", host, flush=True)


for host, integration in (("codex", "codex"), ("qoder", "qodercli"), ("agy", "agy")):
    with tempfile.TemporaryDirectory() as folder:
        delivery(Path(folder), host, integration)

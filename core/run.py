"""Persist one feature run. Launch only verification commands explicitly supplied now."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from project import data, definition, feature_dir, read

CORE = Path(__file__).resolve().parent
SCHEMA = data(CORE / "state-schema.json")
VERSION = SCHEMA["properties"]["schemaVersion"]["const"]
HOSTS = SCHEMA["properties"]["lastTool"]["enum"]
STATE = ".speckit-pipeline-state.json"
LOG = ".speckit-pipeline-log.md"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def snapshot(root):
    # Include tracked files and untracked source, even before the first commit.
    git = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         cwd=root, capture_output=True) if (root / ".git").exists() else None
    if git is not None:
        require(git.returncode == 0, "cannot inventory repository")
        paths = [root / os.fsdecode(p) for p in git.stdout.split(b"\0") if p]
    else:
        paths = []
        def on_error(exc):
            raise exc

        for base, dirs, names in os.walk(root, onerror=on_error):
            dirs[:] = [d for d in dirs if d not in {".git", "node_modules", ".venv", "__pycache__",
                                                     ".pytest_cache", "target", "dist", "build"}]
            paths.extend(Path(base) / name for name in names)
    hashes = {}
    for path in paths:
        rel = path.relative_to(root)
        if path.name in (STATE, LOG) or path.name.startswith(STATE + "."):
            continue
        if path.is_symlink():
            hashes[str(rel)] = ["link", os.readlink(path)]
        elif path.is_file():
            h = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
            hashes[str(rel)] = [path.stat().st_mode, h.hexdigest()]
        elif path.is_dir():
            raise ValueError(f"inspect submodule separately: {rel}")
    return digest(hashes)


def task_rows(feature):
    rows = {}
    fence = None
    for line in read(feature / "tasks.md").splitlines():
        marker = re.match(r"^\s*(" + chr(96) + r"{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
            continue
        if fence:
            continue
        match = re.match(r"^\s*[-*+]\s+\[([ xX])\]\s+(T\d+)\b(.*)", line)
        if match:
            checked, key, body = match.groups()
            require(key not in rows and body.strip(), f"duplicate or empty task {key}")
            rows[key] = {"done": checked != " ", "text": body.strip()}
        elif re.match(r"^\s*[-*+]\s+\[[ xX]\]", line):
            raise ValueError("task row needs an explicit T-number")
    require(rows and not fence, "missing tasks or unclosed code block")
    return rows


def check_schema(value, rule, name="state"):
    """Evaluate the subset used by the bundled schema without a pip dependency."""
    types = {"array": list, "object": dict, "string": str, "integer": int, "boolean": bool}
    if "type" in rule:
        require(type(value) is types[rule["type"]], f"{name}: expected {rule['type']}")
    for key in ("enum", "const"):
        if key in rule:
            require(value in rule[key] if key == "enum" else value == rule[key], f"invalid {name}")
    if isinstance(value, dict):
        for key in rule.get("required", []):
            require(key in value, f"missing {name}.{key}")
        for key, item in value.items():
            child = rule.get("properties", {}).get(key, rule.get("additionalProperties", True))
            require(child is not False, f"unknown {name}.{key}")
            if isinstance(child, dict):
                check_schema(item, child, name + "." + key)
    if isinstance(value, list):
        require(rule.get("minItems", 0) <= len(value) <= rule.get("maxItems", len(value)), name)
        for item in value:
            check_schema(item, rule.get("items", {}), name + "[]")
    if isinstance(value, str):
        require(len(value) >= rule.get("minLength", 0) and re.search(rule.get("pattern", ""), value), name)
    if "minimum" in rule:
        require(value >= rule["minimum"], name)
    for part in rule.get("allOf", []):
        check_schema(value, part, name)
    if "if" in rule:
        try:
            check_schema(value, rule["if"], name)
        except ValueError:
            return
        check_schema(value, rule["then"], name)


def has_analysis_note(note):
    # A bare acknowledgement cannot support resume. Report review stays with the host.
    return isinstance(note, str) and note.strip().casefold() not in ("", "ok")


def route(stage, outcome, planning):
    result = subprocess.run(["bash", str(CORE / "next-stage.sh"), stage, outcome,
                             "planning" if planning else "full"], capture_output=True, text=True)
    require(result.returncode == 0, f"invalid transition {stage} {outcome}")
    return result.stdout.strip()


class Run:
    def __init__(self, root, feature):
        self.root, self.feature = root, feature
        self.path = feature / STATE
        require(not self.path.is_symlink() and not (feature / LOG).is_symlink(), "unsafe state/log path")
        self.state = data(self.path) if self.path.exists() else {}

    def save(self, event):
        s = self.state
        s["lastUpdated"] = now()
        check_schema(s, SCHEMA)
        with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=self.feature,
                                         prefix=STATE + ".", delete=False) as stream:
            json.dump(s, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stream.name, self.path)
        with (self.feature / LOG).open("a", encoding="utf8") as log:
            log.write(f"- {s['lastUpdated']} {s['lastTool']} {event} → {s['nextStage']}\n")
        print(json.dumps({"status": s["status"], "nextStage": s["nextStage"],
                          "blockers": s["blockers"]}, ensure_ascii=False))

    def plans(self):
        result = {}
        for name in ("spec.md", "plan.md", "data-model.md", "tasks.md"):
            p = self.feature / name
            if p.is_file():
                text = read(p)
                if name == "tasks.md":
                    text = re.sub(r"(?m)^(\s*[-*+]\s+)\[[xX]\]", r"\1[ ]", text)
                result[name] = digest(text)
        return result

    def inputs(self, stage):
        needed = ["spec.md"]
        if stage not in ("specify", "clarify"):
            needed.append("plan.md")
        if stage in ("tasks", "analyze", "implement", "verify", "converge"):
            needed.append("tasks.md")
        for name in needed:
            path = self.feature / name
            require(path.is_file() and self.feature in path.resolve().parents and read(path).strip(),
                    f"missing or empty {name}")
            self.state["artifacts"][name] = str(path.relative_to(self.root))
        if "tasks.md" in needed:
            return task_rows(self.feature)

    def current_proof(self):
        s = self.state
        evidence = s.get("evidence")
        if s.get("verificationStatus") != "passed" or not evidence:
            return False
        proof = evidence[-1]
        return (proof["snapshot"] == proof.get("before") == self.fingerprint() and proof["commands"]
                and all(c["exitCode"] == 0 for c in proof["commands"]))

    def fingerprint(self):
        return digest([snapshot(self.root), self.plans(), self.state["definition"]])

    def start(self, host, planning):
        require(not self.path.exists(), "existing state, use resume")
        self.state = dict(schemaVersion=VERSION, feature=str(self.feature.relative_to(self.root)),
                          currentStage="specify", nextStage="clarify", status="in_progress",
                          planningOnly=planning, lastTool=host, completedStages=["intake", "specify"],
                          artifacts={}, assumptions=[], blockers=[], verification=[], evidence=[],
                          verificationStatus="not_run", convergence=dict(passes=0, tasksAppended=0,
                          lastOutcome="not_run"), definition=definition(self.root, CORE, host))
        self.inputs("specify")
        self.save("start")

    def resume(self, host, full):
        s = self.state
        require(s.get("schemaVersion") in ("0.2.0", "0.3.0", "0.3.1", "0.4.0", "0.4.1", VERSION),
                "unrecognized state version")
        prior = s.get("definition")
        current = definition(self.root, CORE, host)
        s.update(lastTool=host, schemaVersion=VERSION, definition=current)
        s.setdefault("evidence", [])
        s.setdefault("verificationStatus", "not_run")
        s.setdefault("convergence", dict(passes=0, tasksAppended=0, lastOutcome="not_run"))
        stage = s["nextStage"]
        if prior != current:
            if prior:
                s.setdefault("previousDefinitions", []).append(prior)
            s["verificationStatus"] = "not_run"
        if full and s["planningOnly"]:
            s["planningOnly"] = False
            if stage == "none":
                stage = "analyze"
        if stage in ("none", "implement", "verify", "converge"):
            missing = next((gate for file, gate in [("spec.md", "specify"), ("plan.md", "plan"),
                                                       ("tasks.md", "tasks")]
                            if not (self.feature / file).is_file() or not read(self.feature / file).strip()), None)
            if missing:
                s.pop("delivery", None)
                s.update(status="paused", nextStage=missing, verificationStatus="not_run",
                         blockers=[f"missing {missing} artifact, restore before continuing"])
                self.save("missing artifact")
                return
            rows = self.inputs("analyze")
            if (prior != current or s.get("analyzed") != self.plans()
                    or not has_analysis_note(s.get("analysis"))
                    or not {"specify", "plan", "tasks", "analyze"} <= set(s["completedStages"])):
                stage = next((gate for gate in ("specify", "plan", "tasks")
                              if gate not in s["completedStages"]), "analyze")
            elif not s["planningOnly"]:
                if "implement" not in s["completedStages"] or not all(r["done"] for r in rows.values()):
                    stage = "implement"
                elif not self.current_proof():
                    stage = "verify"
                elif stage != "none" or s.get("delivery", {}).get("snapshot") != self.fingerprint():
                    stage = "converge"
        if stage != "none":
            s.pop("delivery", None)
            if stage != "converge":
                s["verificationStatus"] = "not_run"
            s.update(status="paused" if s["blockers"] else "in_progress", nextStage=stage)
        self.save("resume")

    def advance(self, stage, result, note):
        s = self.state
        require(stage != "none" and stage == s["nextStage"], "wrong stage, expected " + s["nextStage"])
        require(stage != "verify" or result == "blocked", "use verify with the actual checks")
        require(result != "skipped" or note.strip(), "explain the skipped gate")
        if result == "blocked":
            require(note.strip(), "describe the blocker")
            s.update(status="paused", currentStage=stage, blockers=[note])
            self.save("blocked " + note)
            return
        require(not s["blockers"], "resolve blocker first")
        nxt = route(stage, result, s["planningOnly"])
        rows = self.inputs(stage)
        if stage == "analyze" and result == "passed":
            require(has_analysis_note(note), "record analysis and constraint findings")
            for gate in ("specify", "plan", "tasks"):
                require(gate in s["completedStages"], f"missing prior gate: {gate}")
            s.update(analyzed=self.plans(), analysis=note)
        if stage == "implement":
            require(self.plans() == s.get("analyzed"), "planning changed, resume for analysis")
            s["verificationStatus"] = "not_run"
            if result == "passed":
                require(all(t["done"] for t in rows.values()), "open tasks")
        if stage == "converge":
            self.convergence(result, rows, note)
        if result == "passed" and stage not in s["completedStages"]:
            s["completedStages"].append(stage)
        s.update(currentStage=stage, nextStage=nxt, status="completed" if nxt == "none" else "in_progress")
        self.save(f"{stage} {result} {note}")

    def verify(self, argv):
        s = self.state
        require(s["nextStage"] == "verify" and not s["blockers"] and not s["planningOnly"], "verify out of order")
        rows = self.inputs("verify")
        require(self.plans() == s.get("analyzed") and all(t["done"] for t in rows.values()),
                "changed plan or unfinished tasks")
        commands = [[]]
        for arg in argv:
            if arg == ":::":
                commands.append([])
            else:
                commands[-1].append(arg)
        require(all(commands), "supply required commands separated by :::")
        s["verificationStatus"] = "not_run"
        s["currentStage"] = "verify"
        before = self.fingerprint()
        self.save("verification started")
        results = []
        for command in commands:
            try:
                code = subprocess.run(command, cwd=self.root).returncode
            except OSError as exc:
                print(exc, file=sys.stderr)
                code = 127
            results.append(dict(argv=command, cwd=".", exitCode=code))
            if code:
                break
        after = self.fingerprint()
        ok = not code and before == after
        proof = dict(snapshot=after, before=before, time=now(), commands=results, host=s["lastTool"])
        s["evidence"].append(proof)
        s["verification"].append(json.dumps(results, ensure_ascii=False))
        s.update(verificationStatus="passed" if ok else "failed", verifiedTasks=rows,
                 nextStage=route("verify", "passed" if ok else "needs_fix", False))
        if ok and "verify" not in s["completedStages"]:
            s["completedStages"].append("verify")
        self.save("verification " + s["verificationStatus"])
        require(ok, "verification failed or inputs changed during checks")

    def convergence(self, result, rows, note):
        s = self.state
        conv = s["convergence"]
        require(note.strip(), "supply findings or acceptance evidence")
        conv["passes"] += 1
        if result == "tasks_appended":
            plans = self.plans()
            require(all(plans.get(k) == s["analyzed"].get(k) for k in ("spec.md", "plan.md", "data-model.md")),
                    "planning changed during convergence, resume analysis")
            prior = s["verifiedTasks"]
            added = set(rows) - set(prior)
            require(added and all(rows.get(k) == v for k, v in prior.items())
                    and all(not rows[k]["done"] for k in added), "expected new unchecked tasks")
            issues = {" ".join(rows[k]["text"].casefold().split()) for k in added}
            if issues <= set(s.get("remaining", [])):
                s.update(status="paused", blockers=["repeated convergence findings: " + note])
                self.save("no progress")
                raise ValueError("repeated convergence findings")
            s.update(remaining=sorted(issues), verificationStatus="not_run", analyzed=plans)
            conv["tasksAppended"] += len(added)
        else:
            require(self.current_proof() and rows == s["verifiedTasks"] and all(t["done"] for t in rows.values()),
                    "stale evidence or open tasks, use resume")
            require({"specify", "plan", "tasks", "analyze", "implement", "verify"} <= set(s["completedStages"]),
                    "missing mandatory stages")
            s["delivery"] = dict(snapshot=s["evidence"][-1]["snapshot"], review=note, tasks=sorted(rows))
            if "converge" not in s["completedStages"]:
                s["completedStages"].append("converge")
        conv["lastOutcome"] = result


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="action", required=True)
    for action in ("start", "resume"):
        p = subs.add_parser(action)
        p.add_argument("host", choices=HOSTS)
        p.add_argument("--planning" if action == "start" else "--full", action="store_true")
    p = subs.add_parser("advance")
    p.add_argument("stage")
    p.add_argument("outcome")
    p.add_argument("note", nargs="?", default="")
    subs.add_parser("resolve").add_argument("reason")
    subs.add_parser("verify").add_argument("commands", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    require(not any(CORE.glob("*.new")), "pending pipeline upgrade, review .new files first")
    feature = feature_dir(root)
    fd = os.open(feature, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run = Run(root, feature)
        if args.action == "start":
            run.start(args.host, args.planning)
        elif args.action == "resume":
            run.resume(args.host, args.full)
        else:
            check_schema(run.state, SCHEMA)
            require(run.state["schemaVersion"] == VERSION, "resume first")
            if args.action == "verify":
                run.verify(args.commands)
            elif args.action == "resolve":
                require(run.state["blockers"] and args.reason.strip(), "no blocker or empty reason")
                run.state.update(blockers=[], status="in_progress")
                run.save("resolved " + args.reason)
            else:
                run.advance(args.stage, args.outcome, args.note)
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"pipeline: {exc}")

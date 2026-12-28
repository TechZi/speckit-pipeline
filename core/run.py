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
import time

from project import data, definition, feature_dir, project_inventory, read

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


def prose(lines):
    """Ignore fenced examples in tasks, phase headings and declarations."""
    fence = None
    for index, line in enumerate(lines):
        marker = re.match(r"^\s*(" + chr(96) + r"{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
            continue
        if not fence:
            yield index, line
    require(not fence, "unclosed code block")


def task_rows(feature, *, normalize=False):
    rows = {}
    lines = read(feature / "tasks.md").splitlines(keepends=True)
    for index, line in prose(lines):
        match = re.match(r"^\s*[-*+]\s+\[([ xX])\]\s+(T\d+)\b(.*)", line)
        if match:
            checked, key, body = match.groups()
            require(key not in rows and body.strip(), f"duplicate or empty task {key}")
            if normalize:
                start = match.start(1)
                lines[index] = line[:start] + " " + line[start+1:]
            rows[key] = {"done": checked != " ", "text": body.strip()}
        elif re.match(r"^\s*[-*+]\s+\[[ xX]\]", line):
            raise ValueError("task row needs an explicit T-number")
    require(rows, "missing tasks")
    return "".join(lines) if normalize else rows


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
    return isinstance(note, str) and any(line.strip().casefold() not in ("", "ok")
                                         for line in note.splitlines() if not line.strip().startswith("Background:"))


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

    def plans(self, findings=None):
        names = {"spec.md", "plan.md", "tasks.md"}
        for name in ("data-model.md", "research.md", "architecture.md", "requirements.md"):
            if (self.feature / name).exists() or (self.feature / name).is_symlink():
                names.add(name)
        contracts = self.feature / "contracts"
        require(not contracts.is_symlink(), "unsafe contracts directory")
        if contracts.exists():
            require(contracts.is_dir(), "expected contracts directory")
            for path in contracts.rglob("*"):
                require(not path.is_symlink(), f"unsafe contract: {path}")
                if not path.is_dir():
                    names.add(str(path.relative_to(self.feature)))
        links = set()
        for source in ("spec.md", "plan.md"):
            path = self.feature / source
            require(not path.is_symlink(), f"unsafe design input: {source}")
            for _, line in prose(read(path).splitlines()):
                declared = re.fullmatch(r"\s*Design-Input:\s*(.*)", line, re.I)
                if declared:
                    names.add(declared[1].strip())
                elif findings is not None:
                    # Check direct local files once. Link text never determines intent.
                    for ref in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", line):
                        if ":" not in ref and not ref.endswith("/"):
                            links.add(str(Path(ref)))
        result = {}
        for name in sorted(names):
            path = self.feature / name
            require(not Path(name).is_absolute() and ".." not in Path(name).parts
                    and path.resolve() == path and path.is_file() and path.stat().st_size,
                    f"missing or unsafe design input: {name}")
            key = str(path.relative_to(self.feature))
            result[key] = (digest(task_rows(self.feature, normalize=True)) if key == "tasks.md"
                           else hashlib.sha256(path.read_bytes()).hexdigest())
        for ref in sorted(links - result.keys()):
            require(f"Background: {ref}" in findings.splitlines(),
                    f"unclassified link: {ref}; declare Design-Input or identify as background in findings")
        return result

    def checked_plans(self, inventory=...):
        s = self.state
        require(not s["planningOnly"] and s["status"] in ("in_progress", "completed") and not s["blockers"], "planning only or blocked")
        require(s["definition"] == definition(self.root, CORE, s["lastTool"], inventory), "definition changed: resume")
        plans = self.plans()
        require(s.get("analyzed") == plans and has_analysis_note(s.get("analysis"))
                and {"specify", "plan", "tasks", "analyze"} <= set(s["completedStages"]),
                "analysis missing or stale: resume")
        return plans

    def inspect(self, current=False, inventory=...):
        """Read one feature without routing or writing. Old deliveries may predate later stories."""
        s = self.state
        plans = self.checked_plans(inventory)
        require(not current or s["status"] == "completed", "not delivered")
        info = dict(pipeline=s["definition"]["pipeline"], feature=s["feature"], stage=s["nextStage"], count=len(s["evidence"]),
                    design=s["analysisKey"], canReview=s["nextStage"] == "implement"
                    and "implement" not in s["completedStages"])
        if s["status"] == "completed":
            proof = s["evidence"][-1]
            delivery = s["delivery"]
            rows = task_rows(self.feature)
            require(all(row["done"] for row in rows.values()) and rows == s["verifiedTasks"] and sorted(rows) == delivery["tasks"]
                    and {"implement", "verify", "converge"} <= set(s["completedStages"])
                    and proof["snapshot"] == proof["before"] == delivery["snapshot"]
                    and all(c["exitCode"] == 0 for c in proof["commands"]), "invalid delivery")
            if not current:
                require(self.reports_match(proof), "stale verification or report outside verification")
            if "started" in proof:
                info.update(target=proof.get("target"), started=proof["started"], finished=proof["finished"],
                            reports=[c["report"] for c in proof["commands"]])
            if current:
                info["tree"] = snapshot(self.root)
                require(self.current_proof(info["tree"]), "stale candidate or report outside verification")
            info.update(commands=[c["argv"] for c in proof["commands"]],
                        delivery=digest([plans, s["analysisKey"], s["analysis"], s["definition"], proof, delivery, s["convergence"]]))
        print(json.dumps(info))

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

    def reports_match(self, proof):
        if self.state.get("target") != proof.get("target"):
            return False
        if not proof.get("target") and "started" not in proof:
            return True
        try:
            for command in proof["commands"]:
                name, expected = command["report"]
                path = self.root / name
                if (Path(name).is_absolute() or self.root not in path.parents or path.resolve() != path
                        or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected):
                    return False
                if not proof["started"] <= path.stat().st_mtime_ns <= proof["finished"]:
                    return False
        except (OSError, KeyError, ValueError, TypeError, RuntimeError):
            return False
        return True

    def current_proof(self, tree=None):
        s = self.state
        evidence = s.get("evidence")
        if s.get("verificationStatus") != "passed" or not evidence:
            return False
        proof = evidence[-1]
        return (self.reports_match(proof) and proof["snapshot"] == proof.get("before") == self.fingerprint(tree) and proof["commands"]
                and all(c["exitCode"] == 0 for c in proof["commands"]))

    def fingerprint(self, tree=None):
        return digest([tree or snapshot(self.root), self.plans(), self.state["definition"]])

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

    def resume(self, host, full, target=None):
        s = self.state
        require(s.get("schemaVersion") in ("0.2.0", "0.3.0", "0.3.1", "0.4.0", "0.4.1", VERSION),
                "incompatible state: restore the matching runner")
        if target is not None:
            require(s["schemaVersion"] == VERSION, "restore matching runner")
            check_schema(s, SCHEMA)
            self.checked_plans()
            require(target.strip() and s["lastTool"] == host and "implement" in s["completedStages"]
                    and s["nextStage"] in ("verify", "converge", "none")
                    and all(row["done"] for row in self.inputs("verify").values()), "cannot reverify: resume first")
            if s.get("target") != target:
                require(not any(row.get("target") == target for row in s["evidence"]), "obsolete target")
            elif s["nextStage"] == "verify" or self.reports_match(s["evidence"][-1]):
                require(s["nextStage"] == "verify" or self.current_proof(), "candidate changed: resume first")
                print(json.dumps({k: s[k] for k in ("status", "nextStage", "blockers")}))
                return
            s.pop("delivery", None)
            s.update(target=target, status="in_progress", nextStage="verify", verificationStatus="not_run")
            self.save("reverify")
            return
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
                elif stage != "none" or s.get("delivery", {}).get("snapshot") != s["evidence"][-1]["snapshot"]:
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
        if stage in ("analyze", "implement", "converge"):
            require(s["definition"] == definition(self.root, CORE, s["lastTool"]), "definition changed: resume")
        if stage == "analyze" and result == "passed":
            require(has_analysis_note(note), "record analysis and constraint findings")
            for gate in ("specify", "plan", "tasks"):
                require(gate in s["completedStages"], f"missing prior gate: {gate}")
            plans = self.plans(note)
            s.pop("target", None)
            s["completedStages"] = [g for g in s["completedStages"] if g not in ("implement", "verify", "converge")]
            s.update(verificationStatus="not_run", analyzed=plans, analysis=note, analysisKey=digest([plans, s["definition"]]))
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

    def verify(self, argv, target=None, reports=()):
        s = self.state
        require(s["nextStage"] == "verify" and not s["blockers"] and not s["planningOnly"], "verify out of order")
        require(s["definition"] == definition(self.root, CORE, s["lastTool"]), "definition changed: resume")
        require(target == s.get("target"), "verification target mismatch")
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
        require(not (target or reports) or len(reports) == len(commands), "one fresh --report per command")
        paths = [Path(name) for name in reports]
        require(len(set(paths)) == len(paths) and all(not p.is_absolute() and self.root in p.resolve().parents
                and p.resolve() == p.absolute() and not p.exists() and not p.is_symlink() for p in paths),
                "use new project report paths")
        s["verificationStatus"] = "not_run"
        s["currentStage"] = "verify"
        task_bytes = (self.feature / "tasks.md").read_bytes()
        s["taskPrefix"] = [len(task_bytes), hashlib.sha256(task_bytes).hexdigest()]
        before = self.fingerprint()
        self.save("verification started")
        started = time.time_ns()
        results = []
        for index, command in enumerate(commands):
            if reports:
                path = paths[index]
                start = time.time_ns()
                require(not path.exists() and not path.is_symlink(), "report already exists")
            try:
                code = subprocess.run(command, cwd=self.root).returncode
            except OSError as exc:
                print(exc, file=sys.stderr)
                code = 127
            results.append(dict(argv=command, cwd=".", exitCode=code))
            if code:
                break
            if reports:
                require(path.is_file() and path.resolve() == path.absolute() and path.stat().st_mtime_ns >= start,
                        "missing or stale report")
                results[-1]["report"] = [str(path), hashlib.sha256(path.read_bytes()).hexdigest()]
        after = self.fingerprint()
        ok = not code and before == after
        proof = dict(snapshot=after, before=before, time=now(), commands=results, host=s["lastTool"])
        if reports:
            proof.update(started=started, finished=time.time_ns())
        if target:
            proof["target"] = target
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
            require(plans == {**s["analyzed"], "tasks.md": plans["tasks.md"]},
                    "planning changed during convergence, resume analysis")
            size, expected = s["taskPrefix"]
            updated = (self.feature / "tasks.md").read_bytes()
            require(hashlib.sha256(updated[:size]).hexdigest() == expected, "prior tasks rewritten")
            prior = s["verifiedTasks"]
            added = [key for key in rows if key not in prior]
            require(added and all(rows.get(k) == v for k, v in prior.items())
                    and all(not rows[k]["done"] for k in added), "expected new unchecked tasks")
            # The official phase header and one row per finding may change. No other new body.
            delta = [line.strip() for line in updated[size:].decode().splitlines() if line.strip()]
            phases = [int(m[1]) for _, line in prose(updated[:size].decode("utf-8-sig").splitlines())
                      if (m := re.match(r"## Phase ([0-9]+):", line))]
            header = re.fullmatch(r"## Phase ([1-9][0-9]*): Convergence", delta[0]) if delta else None
            require(len(delta) == len(added) + 1 and header
                    and (not phases or int(header[1]) == max(phases) + 1),
                    "expected a Convergence section with only new tasks")
            last = max(int(k[1:]) for k in prior)
            require(added == [f"T{last+n:03d}" for n in range(1, len(added)+1)], "non-sequential tasks")
            # Spec Kit 1.5.1 append format plus existing localized references. The host checks meaning.
            gap = r"(?:missing|partial|contradicts|unrequested)"
            source = (r".+?(?:\sper\s+|[，,。:：\s](?:依据|根据)\s*)\S.*?"
                      rf"(?:\({gap}\)|（{gap}）)")
            require(all(re.fullmatch(source, rows[k]["text"]) for k in added), "missing source or gap type")
            issues = {" ".join(rows[k]["text"].casefold().split()) for k in added}
            if issues <= set(s.get("remaining", [])):
                s.update(status="paused", blockers=["repeated convergence findings: " + note])
                self.save("no progress")
                raise ValueError("repeated convergence findings")
            s.update(remaining=sorted(issues), verificationStatus="not_run", analyzed=plans)
            conv["tasksAppended"] += len(added)
        else:
            require(self.plans() == s.get("analyzed") and self.current_proof() and rows == s["verifiedTasks"] and all(t["done"] for t in rows.values()),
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
    p.add_argument("--reverify")
    mode = subs.add_parser("inspect").add_mutually_exclusive_group()
    mode.add_argument("--current", action="store_true")
    mode.add_argument("--upstream", type=json.loads, metavar="PAIRS")
    p = subs.add_parser("advance")
    p.add_argument("stage")
    p.add_argument("outcome")
    p.add_argument("note", nargs="?", default="")
    subs.add_parser("resolve").add_argument("reason")
    p = subs.add_parser("verify")
    p.add_argument("--target")
    p.add_argument("--report", action="append", default=[])
    p.add_argument("commands", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    require(not any(CORE.glob("*.new")), "pending pipeline upgrade, review .new files first")
    if args.action == "inspect" and args.upstream is not None:
        require(isinstance(args.upstream, list) and args.upstream, "expected upstream pairs")
        inventory = project_inventory(root)
        for story, directory in args.upstream:
            try:
                require(isinstance(directory, str) and directory.strip(), "missing upstream directory")
                execute(args, root, feature_dir(root, directory), inventory)
            except (ValueError, OSError, KeyError, TypeError, IndexError) as exc:
                raise ValueError(f"upstream {story} needs reconciliation: {exc}") from exc
    else:
        execute(args, root, feature_dir(root))


def execute(args, root, feature, inventory=...):
    fd = os.open(feature, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run = Run(root, feature)
        if run.state:
            require(run.state.get("feature") == str(feature.relative_to(root)), "feature mismatch")
        if args.action == "start":
            run.start(args.host, args.planning)
        elif args.action == "resume":
            run.resume(args.host, args.full, args.reverify)
        else:
            require(run.state.get("schemaVersion") == VERSION, "incompatible state: restore matching runner")
            check_schema(run.state, SCHEMA)
            if args.action == "inspect":
                run.inspect(args.current, inventory)
            elif args.action == "verify":
                run.verify(args.commands, args.target, args.report)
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
    except (ValueError, OSError, KeyError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        sys.exit(f"pipeline: {exc}")

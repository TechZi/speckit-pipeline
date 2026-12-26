#!/usr/bin/env bash
# Run with a real Specify CLI and Python 3. Only temporary projects are modified.
set -euo pipefail
CLI="$(cd "$(dirname "$0")/.." && pwd)/bin/speckit-pipeline"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
unset SPECIFY_FEATURE_DIRECTORY
specify --version
for integration in codex agy claude qodercli cursor-agent; do
  case "$integration" in
    qodercli) tool=qoder ;;
    cursor-agent) tool=cursor ;;
    *) tool="$integration" ;;
  esac
  specify init "$tool" --integration "$integration" --script sh --ignore-agent-tools --non-interactive
  (
    cd "$tool"
    cp .specify/integration.json original.json
    "$CLI" install --tool "$tool"
    "$CLI" doctor | tee native.out
    if grep -q '^fallback:' native.out; then exit 1; fi
    bash "$(dirname "$CLI")/../test/flow.sh" "$PWD" "$tool"
    if [ "$tool" = agy ] || [ "$tool" = codex ]; then
      other=agy
      if [ "$tool" = agy ]; then other=codex; fi
      "$CLI" install --tool "$other"
      "$CLI" doctor | tee shared.out
      grep -q "^fallback: $other " shared.out
      "$CLI" uninstall --tool "$other"
      "$CLI" doctor
    fi
    cmp original.json .specify/integration.json
    mkdir -p 'docs/custom feature'
    printf '{"feature_directory":"docs/custom feature"}\n' > .specify/feature.json
    bash .specify/scripts/bash/check-prerequisites.sh --paths-only --json > paths.json
    python3 - "$tool" <<'PY'
import json
import sys
from pathlib import Path

core = Path(".specify/pipeline")
config = json.loads((core / "adapters.json").read_text())
adapter = config["tools"][sys.argv[1]]
for stage in config["stages"]:
    path = Path(adapter["stageArtifact"].format(stage=stage))
    assert path.is_file(), path
    prefix = "$" if sys.argv[1] == "codex" else "/"
    assert adapter["invoke"].format(stage=stage) == prefix + path.parent.name, path
    assert path.read_text().strip()
assert Path(adapter["entry"]).is_file()
schema = json.loads((core / "state-schema.json").read_text())
assert sys.argv[1] in schema["properties"]["lastTool"]["enum"]
resolved = Path(json.loads(Path("paths.json").read_text())["FEATURE_DIR"])
assert resolved.samefile("docs/custom feature"), resolved
PY
    # Exercise Spec Kit's real artifact checks with a missing and then repaired task file.
    feature='docs/custom feature'
    printf '# Spec\nPrint the project name.\n' > "$feature/spec.md"
    printf '# Plan\nUse a shell script.\n' > "$feature/plan.md"
    check=(bash .specify/scripts/bash/check-prerequisites.sh --require-tasks --json)
    if "${check[@]}" >check.out 2>&1; then
      echo "Unexpected success with no tasks.md" >&2
      exit 1
    fi
    grep -q 'tasks.md' check.out
    printf '# Tasks\n- [ ] T001 Print project name\n' > "$feature/tasks.md"
    "${check[@]}" >check.out
    # Simulate the implementation edits, use actual check results for routing.
    route() { bash .specify/pipeline/next-stage.sh "$1" "$2" full; }
    verify() {
      if [ "$(bash name.sh)" = "$tool" ]; then route verify passed; else route verify needs_fix; fi
    }
    printf 'echo wrong\n' > name.sh
    [ "$(route implement passed)" = verify ]
    [ "$(verify)" = implement ]
    printf 'echo %s\n' "$tool" > name.sh
    [ "$(route implement passed)" = verify ]
    [ "$(verify)" = converge ]
    if [ "$tool" = qoder ]; then
      printf -- '---\nname: invalid\n---\n' > .qoder/skills/speckit-implement/SKILL.md
      if "$CLI" doctor >drift.out; then exit 1; fi
      grep -q 'modified managed files' drift.out
      grep -q 'invalid skill name' drift.out
    fi
    echo "PASS: $tool"
  )
done

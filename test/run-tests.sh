#!/usr/bin/env bash
set -euo pipefail

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
CLI="$ROOT/bin/speckit-pipeline"
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT
PIPELINE_STAGES="specify clarify plan checklist tasks analyze implement converge"

fail() { echo "FAIL: $*" >&2; exit 1; }
assert_file() { [ -f "$1" ] || fail "expected file: $1"; }
assert_no_file() { [ ! -e "$1" ] || fail "expected no file: $1"; }
assert_contains() { grep -Fq "$2" "$1" || fail "expected $1 to contain $2"; }

expect_conflict() {
  rc=0
  "$@" >"$TMP_ROOT/output" || rc=$?
  [ "$rc" = 2 ] || fail "expected conflict status 2, got $rc"
}

make_project() {
  dir="$TMP_ROOT/$1"
  mkdir -p "$dir/.specify" "$dir/specs/001-demo"
  printf '{"feature_directory":"specs/001-demo"}\n' > "$dir/.specify/feature.json"
  printf '# Demo\n' > "$dir/specs/001-demo/spec.md"
  echo "$dir"
}

add_codex_artifacts() {
  p="$1"
  for s in $PIPELINE_STAGES; do
    mkdir -p "$p/.agents/skills/speckit-$s"
    printf -- '---\nname: speckit-%s\n---\n' "$s" > "$p/.agents/skills/speckit-$s/SKILL.md"
  done
}

add_qoder_artifacts() {
  p="$1"
  mkdir -p "$p/.qoder/commands"
  for s in $PIPELINE_STAGES; do
    printf -- '---\ndescription: speckit %s\n---\n' "$s" > "$p/.qoder/commands/speckit.$s.md"
  done
}

for t in codex qoder claude cursor; do
  assert_file "$ROOT/templates/$t/SKILL.md.template"
done
[ -z "$(find "$ROOT/templates" -iname SKILL.md)" ] || fail "discoverable template"

p="$(make_project codex)"
add_codex_artifacts "$p"
"$CLI" install --tool codex --project "$p" >"$TMP_ROOT/output"
assert_file "$p/.agents/skills/speckit-pipeline/SKILL.md"
assert_file "$p/.specify/pipeline/pipeline.md"
assert_contains "$p/.specify/pipeline/config.json" '"version": "0.6.1-rc.3"'
"$CLI" doctor --project "$p" >"$TMP_ROOT/output"

runner="$p/.specify/pipeline/run.py"
printf '# different runner\n' >> "$runner"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output"; then fail "mixed runner accepted"; fi
assert_contains "$TMP_ROOT/output" "run.py differs"
cp "$ROOT/core/run.py" "$runner"

ui="$p/.agents/skills/speckit-pipeline/agents/openai.yaml"
cmp "$ROOT/agents/openai.yaml" "$ui"
printf 'local metadata\n' > "$ui"
expect_conflict "$CLI" upgrade --project "$p"
cmp "$ROOT/agents/openai.yaml" "$ui.new"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output"; then fail "pending metadata passed"; fi
"$CLI" uninstall --tool codex --project "$p"
assert_contains "$ui" 'local metadata'

p="$(make_project antigravity)"
add_codex_artifacts "$p"
entry="$p/.agents/skills/speckit-pipeline/SKILL.md"
"$CLI" install --tool antigravity --project "$p" >"$TMP_ROOT/output"
"$CLI" upgrade --project "$p" >"$TMP_ROOT/output"
"$CLI" doctor --project "$p" >"$TMP_ROOT/output"
assert_contains "$TMP_ROOT/output" "installed wrappers: agy"
assert_contains "$TMP_ROOT/output" 'agy: /speckit-{stage}'
assert_contains "$entry" "host: codex or agy"
assert_no_file "$p/.specify/pipeline/owners/codex"
"$CLI" uninstall --tool codex --project "$p" >"$TMP_ROOT/output"
assert_file "$entry"
"$CLI" install --tool codex --project "$p" >"$TMP_ROOT/output"
assert_no_file "$entry.new"
"$CLI" uninstall --tool agy --project "$p" >"$TMP_ROOT/output"
assert_file "$entry"
"$CLI" doctor --project "$p" >"$TMP_ROOT/output"
assert_contains "$TMP_ROOT/output" "installed wrappers: codex"
"$CLI" install --tool agy --project "$p" >"$TMP_ROOT/output"
"$CLI" uninstall --tool codex --project "$p" >"$TMP_ROOT/output"
assert_file "$entry"
"$CLI" uninstall --tool antigravity --project "$p" >"$TMP_ROOT/output"
assert_no_file "$entry"
assert_no_file "${entry%/*}/agents/openai.yaml"
assert_file "$p/.agents/skills/speckit-specify/SKILL.md"

p="$(make_project pre040)"
add_codex_artifacts "$p"
entry="$p/.agents/skills/speckit-pipeline/SKILL.md"
mkdir -p "$(dirname "$entry")"
printf 'legacy codex only\n' > "$entry"
expect_conflict "$CLI" install --tool agy --project "$p"
assert_file "$entry.new"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output"; then
  fail "doctor accepted a Codex-only entry for Antigravity"
fi
assert_contains "$TMP_ROOT/output" "incompatible:"
"$CLI" upgrade --project "$p" --force >"$TMP_ROOT/output"
"$CLI" doctor --project "$p" >"$TMP_ROOT/output"
assert_contains "$TMP_ROOT/output" "installed wrappers: codex agy"
assert_no_file "$entry.new"
printf 'invalid JSON\n' > "$p/.specify/pipeline/adapters.json"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output" 2>&1; then
  fail "doctor accepted invalid adapters"
fi

p="$(make_project qoder)"
add_qoder_artifacts "$p"
"$CLI" install --tool qoder --project "$p" >"$TMP_ROOT/output"
assert_file "$p/.qoder/skills/speckit-pipeline/SKILL.md"
assert_file "$p/.specify/pipeline/adapters.json"
"$CLI" doctor --project "$p" >"$TMP_ROOT/output"

assert_contains "$TMP_ROOT/output" "ok: qoder stage artifact .qoder/commands/speckit.plan.md"

p="$(make_project 'qoder skills')"
for s in $PIPELINE_STAGES; do
  mkdir -p "$p/.qoder/skills/speckit-$s"
  printf -- '---\nname: speckit-%s\n---\n' "$s" > "$p/.qoder/skills/speckit-$s/SKILL.md"
done
"$CLI" install --tool qoder --project "$p" >"$TMP_ROOT/output"
"$CLI" doctor --project "$p" >"$TMP_ROOT/output"
for s in $PIPELINE_STAGES; do
  assert_contains "$TMP_ROOT/output" "ok: qoder stage artifact .qoder/skills/speckit-$s/SKILL.md"
done
core="$p/.specify/pipeline"
assert_contains "$core/adapters.json" '"invoke": "/speckit-{stage}"'
assert_contains "$core/adapters.json" '"invoke": "/speckit.{stage}"'
mv "$p/.qoder/skills/speckit-plan" "$p/disabled-plan"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output"; then
  fail "doctor should fail when both Qoder layouts lack plan"
fi
assert_contains "$TMP_ROOT/output" "missing: qoder stage artifact .qoder/skills/speckit-plan/SKILL.md"
add_qoder_artifacts "$p"
"$CLI" doctor --project "$p" >"$TMP_ROOT/output"
assert_contains "$TMP_ROOT/output" "ok: qoder stage artifact .qoder/commands/speckit.plan.md"
assert_contains "$TMP_ROOT/output" "ok: qoder stage artifact .qoder/skills/speckit-converge/SKILL.md"

# The agent follows the installed instructions. The installer must preserve existing state.
feature="$p/docs/custom feature"
mkdir -p "$feature"
printf '{"feature_directory":"docs/custom feature"}\n' > "$p/.specify/feature.json"
printf '{"schemaVersion":"0.3.0"}\n' > "$feature/.speckit-pipeline-state.json"
printf 'previous log\n' > "$feature/.speckit-pipeline-log.md"
printf '{"version":"0.3.0"}\n' > "$core/config.json"
expect_conflict "$CLI" upgrade --project "$p"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output"; then fail "pending upgrade passed"; fi
assert_contains "$TMP_ROOT/output" "config.json.new"
assert_contains "$core/config.json.new" '"version": "0.6.1-rc.3"'
"$CLI" upgrade --project "$p" --force >"$TMP_ROOT/output"
assert_contains "$core/config.json" '"version": "0.6.1-rc.3"'
assert_contains "$core/state-schema.json" '"const": "0.6.0"'
for doc in pipeline.md handoff.md; do
  assert_contains "$core/$doc" '.specify/feature.json'
  assert_contains "$core/$doc" '<feature_directory>/.speckit-pipeline-state.json'
  assert_contains "$core/$doc" '<feature_directory>/.speckit-pipeline-log.md'
done
assert_contains "$p/.specify/feature.json" 'docs/custom feature'
assert_contains "$feature/.speckit-pipeline-state.json" '0.3.0'
assert_contains "$feature/.speckit-pipeline-log.md" 'previous log'
assert_no_file "$p/specs/001-demo/.speckit-pipeline-state.json"

p="$(make_project all)"
add_codex_artifacts "$p"
add_qoder_artifacts "$p"
for t in claude cursor; do
  for s in $PIPELINE_STAGES; do
    mkdir -p "$p/.$t/skills/speckit-$s"
    printf -- '---\nname: speckit-%s\n---\n' "$s" > "$p/.$t/skills/speckit-$s/SKILL.md"
  done
done
"$CLI" install --tool all --project "$p" >"$TMP_ROOT/output"
assert_file "$p/.agents/skills/speckit-pipeline/SKILL.md"
assert_file "$p/.claude/skills/speckit-pipeline/SKILL.md"
assert_file "$p/.qoder/skills/speckit-pipeline/SKILL.md"
assert_file "$p/.cursor/skills/speckit-pipeline/SKILL.md"
"$CLI" doctor --project "$p" >"$TMP_ROOT/output"

p="$TMP_ROOT/missing-specify"
mkdir -p "$p"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output" 2>&1; then
  fail "doctor should fail without .specify"
fi
assert_contains "$TMP_ROOT/output" "missing: .specify"

p="$(make_project missing-artifacts)"
"$CLI" install --tool codex --project "$p" >"$TMP_ROOT/output"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output" 2>&1; then
  fail "doctor should fail without stage artifacts"
fi
assert_contains "$TMP_ROOT/output" "missing: codex stage artifact"

p="$(make_project missing-optional-stages)"
for s in specify plan tasks analyze implement converge; do
  mkdir -p "$p/.agents/skills/speckit-$s"
  printf -- '---\nname: speckit-%s\n---\n' "$s" > "$p/.agents/skills/speckit-$s/SKILL.md"
done
"$CLI" install --tool codex --project "$p" >"$TMP_ROOT/output"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output" 2>&1; then
  fail "doctor should fail without clarify and checklist artifacts"
fi
assert_contains "$TMP_ROOT/output" "missing: codex stage artifact .agents/skills/speckit-clarify/SKILL.md"
assert_contains "$TMP_ROOT/output" "missing: codex stage artifact .agents/skills/speckit-checklist/SKILL.md"

p="$(make_project missing-converge)"
for s in specify clarify plan checklist tasks analyze implement; do
  mkdir -p "$p/.agents/skills/speckit-$s"
  printf -- '---\nname: speckit-%s\n---\n' "$s" > "$p/.agents/skills/speckit-$s/SKILL.md"
done
"$CLI" install --tool codex --project "$p" >"$TMP_ROOT/output"
if "$CLI" doctor --project "$p" >"$TMP_ROOT/output" 2>&1; then
  fail "doctor should fail without converge artifact"
fi
assert_contains "$TMP_ROOT/output" "missing: codex stage artifact .agents/skills/speckit-converge/SKILL.md"

p="$(make_project conflict)"
add_codex_artifacts "$p"
"$CLI" install --tool codex --project "$p" >"$TMP_ROOT/output"
printf 'local edit\n' >> "$p/.agents/skills/speckit-pipeline/SKILL.md"
expect_conflict "$CLI" install --tool codex --project "$p"
assert_file "$p/.agents/skills/speckit-pipeline/SKILL.md.new"
printf 'user pending merge\n' > "$p/.agents/skills/speckit-pipeline/SKILL.md.new"
expect_conflict "$CLI" upgrade --project "$p"
assert_contains "$p/.agents/skills/speckit-pipeline/SKILL.md.new" "user pending merge"
"$CLI" install --tool codex --project "$p" --force >"$TMP_ROOT/output"
assert_no_file "$p/.agents/skills/speckit-pipeline/SKILL.md.new"

mkdir -p "$TMP_ROOT/bad/.specify/pipeline/config.json"
if "$CLI" install --tool agy --project "$TMP_ROOT/bad" >"$TMP_ROOT/output" 2>&1; then
  fail "invalid destination was ignored"
fi
p="$(make_project uninstall)"
add_qoder_artifacts "$p"
mkdir -p "$p/specs/001-demo"
printf '{}\n' > "$p/specs/001-demo/.speckit-pipeline-state.json"
printf 'log\n' > "$p/specs/001-demo/.speckit-pipeline-log.md"
"$CLI" install --tool qoder --project "$p" >"$TMP_ROOT/output"
"$CLI" uninstall --tool qoder --project "$p" >"$TMP_ROOT/output"
assert_no_file "$p/.qoder/skills/speckit-pipeline/SKILL.md"
assert_file "$p/specs/001-demo/.speckit-pipeline-state.json"
assert_file "$p/specs/001-demo/.speckit-pipeline-log.md"

"$CLI" --help >"$TMP_ROOT/output"
assert_contains "$TMP_ROOT/output" "speckit-pipeline 0.6.1-rc.3"

p="$TMP_ROOT/piped-install"
mkdir -p "$p/bin" "$p/fakebin"
printf '#!/usr/bin/env bash\necho FAKE_LOCAL "$@"\n' > "$p/bin/speckit-pipeline"
chmod +x "$p/bin/speckit-pipeline"
printf '#!/usr/bin/env bash\necho FAKE_CURL\nexit 42\n' > "$p/fakebin/curl"
chmod +x "$p/fakebin/curl"
if (cd "$p" && PATH="$p/fakebin:$PATH" bash -s -- --tool codex --project "$p" < "$ROOT/install.sh") >"$TMP_ROOT/output" 2>&1; then
  fail "piped install should not complete with fake curl"
fi
assert_contains "$TMP_ROOT/output" "FAKE_CURL"
if grep -q "FAKE_LOCAL" "$TMP_ROOT/output"; then
  fail "piped install should not execute cwd bin/speckit-pipeline"
fi

for host in codex qoder agy; do
  p="$(make_project "flow-$host")"
  "$CLI" install --tool "$host" --project "$p" >"$TMP_ROOT/output"
  bash "$ROOT/test/flow.sh" "$p" "$host"
done
echo "All tests passed"

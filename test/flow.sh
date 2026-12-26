#!/usr/bin/env bash
# Exercise the installed transition rules with simulated agent outcomes.
set -euo pipefail
core="$1/.specify/pipeline"
host="$2"
router="$core/next-stage.sh"
mode=full
stage=intake
step() {
  actual="$(bash "$router" "$stage" "$1" "$mode")"
  if [ "$actual" != "$2" ]; then
    echo "$host: $stage $1 returned $actual, expected $2" >&2
    exit 1
  fi
  stage="$actual"
}
for mode in planning full; do
  stage=intake
  step passed specify
  step passed clarify
  if [ "$mode" = planning ]; then step skipped plan; else step passed plan; fi
  step passed checklist
  if [ "$mode" = planning ]; then step skipped tasks; else step passed tasks; fi
  step passed analyze
  step repaired analyze
  if [ "$mode" = planning ]; then
    step passed none
    continue
  fi
  step passed implement
  step retry implement
  step passed verify
  step needs_fix implement
  step passed verify
  step repaired verify
  step passed converge
  step tasks_appended implement
  step passed verify
  step passed converge
  step converged none
done
for stage in intake specify clarify plan checklist tasks analyze implement verify converge; do
  step blocked paused
done
for invalid in 'implement passed planning' 'verify failed full' 'analyze critical full' \
               'converge passed full' 'implement converged full' 'tasks skipped full'; do
  if bash "$router" $invalid >/dev/null 2>&1; then
    echo "$host accepted invalid transition $invalid" >&2
    exit 1
  fi
done
echo "Transition tests passed for $host"

#!/usr/bin/env bash
# Pure transition function. The host supplies observed results and persists state.
set -eu
if [ "$#" -ne 3 ]; then
  echo "usage: bash next-stage.sh STAGE OUTCOME full|planning" >&2
  exit 2
fi
case "$3" in full|planning) ;; *) exit 2 ;; esac
case "$1" in
  intake|specify|clarify|plan|checklist|tasks|analyze) ;;
  implement|verify|converge) [ "$3" = full ] || exit 2 ;;
  *) exit 2 ;;
esac
case "$1:$2" in
  *:blocked) echo paused ;;
  intake:passed) echo specify ;;
  specify:passed) echo clarify ;;
  clarify:passed|clarify:skipped) echo plan ;;
  plan:passed) echo checklist ;;
  checklist:passed|checklist:skipped) echo tasks ;;
  tasks:passed) echo analyze ;;
  analyze:repaired) echo analyze ;;
  analyze:passed)
    if [ "$3" = planning ]; then echo none; else echo implement; fi ;;
  implement:passed|verify:repaired) echo verify ;;
  implement:retry|verify:needs_fix|converge:tasks_appended) echo implement ;;
  verify:passed) echo converge ;;
  converge:converged) echo none ;;
  *) echo "invalid outcome $2 for $1" >&2; exit 2 ;;
esac

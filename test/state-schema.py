"""Validate saved state against the same schema installed in projects."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator

schema = json.loads((Path(__file__).resolve().parents[1] / "core/state-schema.json").read_text())
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
for host in ("codex", "qoder", "agy", "claude", "cursor"):
    state = dict(
        schemaVersion="0.5.0", feature="demo", currentStage="verify",
        completedStages=["specify", "plan", "tasks", "analyze", "implement"],
        nextStage="verify", status="in_progress", planningOnly=False,
        lastTool=host, lastUpdated="2026-12-26", artifacts={}, assumptions=[],
        blockers=[], verification=[], verificationStatus="not_run",
        convergence=dict(passes=0, lastOutcome="not_run", tasksAppended=0),
    )
    validator.validate(state)
    validator.validate(dict(state, status="paused", blockers=["Missing compiler"]))
    done = dict(state, currentStage="completed", nextStage="none", status="completed")
    validator.validate(dict(done, planningOnly=True, completedStages=["specify", "plan", "tasks", "analyze"]))
    assert not validator.is_valid(done)
    done.update(verificationStatus="passed", verification=["tests passed"],
                convergence=dict(passes=2, lastOutcome="converged", tasksAppended=1))
    assert not validator.is_valid(done)
    done.update(evidence=[dict(snapshot="a"*64, time="now", host=host,
                               commands=[dict(argv=["make"], cwd=".", exitCode=0)])],
                delivery=dict(snapshot="a"*64, review="confirmed", tasks=["T001"]))
    validator.validate(done)
    for invalid in (
        dict(verificationStatus="failed"), dict(verification=[]), dict(verification=[" "]),
        dict(blockers=["Pending decision"]), dict(nextStage="verify"),
        dict(convergence=dict(passes=1, lastOutcome="tasks_appended", tasksAppended=1)),
        dict(convergence=dict(passes=0, lastOutcome="converged", tasksAppended=0)),
    ):
        assert not validator.is_valid(dict(done, **invalid)), invalid
print("State schema tests passed")

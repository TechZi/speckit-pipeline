"""Exercise the standalone Runner with scripted Analyze decisions in temporary projects."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "test/fixtures/analyze"


def writer(path):
    return [sys.executable, "-B", "-c",
            "import pathlib,sys; pathlib.Path(sys.argv[1]).write_text(sys.argv[1])", path]


class Runner(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / ".gitignore").write_text(".proof/\n")
        (self.root / ".proof").mkdir()
        shutil.copytree(ROOT / "core", self.root / ".specify/pipeline")
        memory = self.root / ".specify/memory"
        memory.mkdir()
        shutil.copyfile(SAMPLES / "constitution.md", memory / "constitution.md")

    def cli(self, *args, error=None):
        result = subprocess.run([sys.executable, "-B", ".specify/pipeline/run.py", *args],
                                env=dict(os.environ, SPECIFY_FEATURE_DIRECTORY=self.feature),
                                cwd=self.root, capture_output=True, text=True)
        if error:
            self.assertNotEqual(result.returncode, 0, args)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, (args, result.stderr))
        return result.stdout

    def prepare(self, name="001-prepare-products", issue=False):
        self.feature = "specs/" + name
        folder = self.root / self.feature
        shutil.copytree(SAMPLES / "control", folder)
        tasks = folder / "tasks.md"
        if issue:
            shutil.copyfile(SAMPLES / "issue/tasks.md", tasks)
        self.cli("start", "codex")
        for stage in ("clarify", "plan", "checklist", "tasks"):
            self.cli("advance", stage, "passed", "fixture")
        if issue:
            self.cli("advance", "analyze", "blocked", "cost type and missing duplicate checks")
            self.cli("advance", "analyze", "passed", "premature approval", error="resolve blocker first")
            return
        self.cli("advance", "analyze", "passed", "AC01 -> T003-T006, check all SKU combinations")
        self.assertTrue(json.loads(self.cli("inspect"))["canReview"])
        tasks.write_text(tasks.read_text().replace("[ ]", "[x]"))
        self.cli("advance", "implement", "passed", "fixture")

    def finish(self):
        self.cli("advance", "converge", "converged", "fixture")
        return json.loads(self.cli("inspect", "--current"))

    def test_analyze_block(self):
        self.assertIn("Product.cost — int", (SAMPLES / "control/data-model.md").read_text())
        control = (SAMPLES / "control/tasks.md").read_text()
        issue = (SAMPLES / "issue/tasks.md").read_text()
        self.assertIn("Product.cost（int，分）", control)
        self.assertIn("Product.cost（str，分）", issue)
        for requirement in ("四种可售组合", "duplicate SKU"):
            self.assertIn(requirement, control)
            self.assertNotIn(requirement, issue)
        self.prepare(issue=True)
        state = json.loads((self.root / self.feature / ".speckit-pipeline-state.json").read_text())
        self.assertEqual(state["nextStage"], "analyze")
        self.assertEqual(state["status"], "paused")

    def test_reports(self):
        self.prepare()
        a, b = ".proof/a", ".proof/b"
        commands = [*writer(a), ":::", *writer(b)]
        self.cli("verify", "--report", a, *commands, error="one fresh --report per command")
        self.cli("verify", "--report", a, "--report", b, *writer(a), error="one fresh --report per command")
        self.cli("verify", "--report", a, "--report", a, *commands, error="use new project report paths")
        self.cli("verify", "--report", b, "--report", a, *commands, error="missing or stale report")
        self.cli("verify", "--report", a, "--report", b, *commands, error="use new project report paths")
        (self.root / a).unlink()
        self.cli("verify", "--report", a, "--report", b, *commands)
        info = self.finish()
        self.assertEqual(info["commands"], [writer(a), writer(b)])
        self.assertEqual(info["reports"], [[p, hashlib.sha256(p.encode()).hexdigest()] for p in (a, b)])
        path = self.root / b
        stamp = path.stat().st_mtime_ns
        path.write_text("x" * len(b))
        os.utime(path, ns=(stamp, stamp))
        self.cli("inspect", "--current", error="stale candidate")
        path.unlink()
        self.cli("inspect", error="stale verification")

    def test_reverify(self):
        self.prepare()
        self.cli("verify", sys.executable, "-B", "-c", "pass")
        self.assertNotIn("reports", self.finish())
        self.cli("resume", "codex", "--reverify", "R1")
        path = ".proof/retry"
        self.cli("verify", "--report", path, *writer(path), error="target mismatch")
        self.cli("verify", "--target", "old", "--report", path, *writer(path), error="target mismatch")
        self.cli("verify", "--target", "R1", *writer(path), error="one fresh --report per command")
        self.cli("verify", "--target", "R1", "--report", path, *writer(path))
        (self.root / path).unlink()
        self.cli("advance", "converge", "converged", "fixture", error="stale evidence")
        self.cli("resume", "codex", "--reverify", "R1")
        self.cli("verify", "--target", "R1", "--report", path, *writer(path))
        self.assertEqual(self.finish()["target"], "R1")
        self.cli("resume", "codex", "--reverify", "R2")
        self.cli("resume", "codex", "--reverify", "R1", error="obsolete target")

    def test_batch(self):
        pairs, expected = [], []
        for name in ("one", "two"):
            self.prepare(name)
            path = ".proof/" + name
            self.cli("verify", "--report", path, *writer(path))
            self.finish()
            pairs.append([name, self.feature])
            expected.append(json.loads(self.cli("inspect")))
        args = ["inspect", "--upstream", json.dumps(pairs[::-1])]
        self.assertEqual([json.loads(row) for row in self.cli(*args).splitlines()], expected[::-1])
        (self.root / ".proof/one").unlink()
        self.cli(*args, error="upstream one needs reconciliation")


if __name__ == "__main__":
    unittest.main()

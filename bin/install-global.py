"""Install the Codex package and deduplicate the named local projects in Codex only."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
DEST = HOME / "skills/speckit-pipeline"
ENTRY = Path(".agents/skills/speckit-pipeline/SKILL.md")


def install():
    if DEST == ROOT or DEST in ROOT.parents or DEST.is_symlink() or DEST.parent.is_symlink():
        raise SystemExit("Install from a separate checkout into a regular skills directory")
    if DEST.exists():
        if not (DEST / "SKILL.md").is_file() or any(p.is_symlink() for p in DEST.rglob("*")):
            raise SystemExit("Review existing installation before replacing it")
        for path in DEST.rglob("SKILL.md"):
            if path == DEST / "SKILL.md":
                continue
            rel = path.relative_to(DEST)
            template = ROOT / rel.with_suffix(".md.template")
            if (rel.parts[0] != "templates" or not template.is_file()
                    or path.read_bytes().replace(b"# Speckit Pipeline", b"# Spec Kit Pipeline")
                    != template.read_bytes()):
                raise SystemExit(f"Review custom skill before upgrading: {path}")
    DEST.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        stage = Path(tmp) / "package"
        if DEST.exists():
            shutil.copytree(DEST, stage)
            for old in (stage / "templates").glob("*/SKILL.md"):
                old.unlink()
        else:
            stage.mkdir()
        for name in ("SKILL.md", "README.md", "CHANGELOG.md", "LICENSE", "install.sh"):
            shutil.copy2(ROOT / name, stage)
        for name in ("agents", "bin", "core", "references", "templates", "test"):
            shutil.copytree(ROOT / name, stage / name, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
        if list(stage.rglob("SKILL.md")) != [stage / "SKILL.md"]:
            raise SystemExit("Unexpected nested skill in package")
        backup = None
        if DEST.exists():
            backup = Path(tempfile.mkdtemp(prefix="speckit-backup-", dir=HOME)) / DEST.name
            DEST.rename(backup)
            print("Previous package:", backup)
        try:
            stage.rename(DEST)
        except OSError:
            if backup:
                backup.rename(DEST)
            raise
    print("Installed:", DEST)


def deduplicate(projects):
    with subprocess.Popen(["codex", "app-server"], cwd=HOME, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as proc:
        def request(method, params, ident=None):
            message = dict(jsonrpc="2.0", method=method, params=params)
            if ident is not None:
                message["id"] = ident
            print(json.dumps(message), file=proc.stdin, flush=True)
            if ident is None:
                return
            for line in proc.stdout:
                reply = json.loads(line)
                if reply.get("id") == ident:
                    if "error" in reply:
                        raise SystemExit(reply["error"])
                    return reply["result"]
            raise SystemExit("Codex closed the connection")

        try:
            request("initialize", {"clientInfo": {"name": "speckit-pipeline", "version": "1"}}, 1)
            request("initialized", {})
            for i, project in enumerate(projects):
                entry = project / ENTRY
                template = ROOT / "templates/codex/SKILL.md.template"
                if entry.resolve() != entry or not entry.is_file() or entry.read_bytes() != template.read_bytes():
                    raise SystemExit(f"Upgrade the project wrapper first: {entry}")
                result = request("skills/list", {"cwds": [str(project)], "forceReload": True}, 2*i+2)
                active = {s["path"] for s in result["data"][0]["skills"] if s["enabled"]}
                if str(DEST / "SKILL.md") not in active:
                    raise SystemExit("Global skill inactive, keeping project entry enabled")
                if str(entry) in active:
                    status = request("skills/config/write", {"path": str(entry), "enabled": False}, 2*i+3)
                    if status["effectiveEnabled"]:
                        raise SystemExit(f"Codex still enables {entry}")
                    print("Hidden in Codex only:", entry)
        finally:
            proc.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projects", nargs="*", type=Path, help="Hide duplicate project entries in Codex")
    args = parser.parse_args()
    install()
    if args.projects:
        deduplicate([p.resolve() for p in args.projects])

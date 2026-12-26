"""Check global upgrades in an isolated Codex home. Never change user settings."""
from pathlib import Path
import os
import subprocess
import shutil
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    home = base / "home"
    package = home / "skills/speckit-pipeline"
    project = base / "demo project"
    project.mkdir()
    env = dict(os.environ, CODEX_HOME=str(home))
    cli = root / "bin/speckit-pipeline"
    install = [sys.executable, "-B", root / "bin/install-global.py"]
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    for host in ("codex", "agy", "qoder"):
        subprocess.run([cli, "install", "--tool", host], cwd=project, env=env,
                       stdout=subprocess.DEVNULL, check=True)
    subprocess.run(install, env=env, check=True)
    for template in (package / "templates").glob("*/SKILL.md.template"):
        template.rename(template.with_suffix(""))
    old = package / "templates/codex/SKILL.md"
    original = old.read_bytes()
    old.write_text("local edits")
    assert subprocess.run(install, env=env).returncode != 0
    assert old.read_text() == "local edits"
    old.write_bytes(original)
    subprocess.run(install, env=env, check=True)
    assert list(package.rglob("SKILL.md")) == [package / "SKILL.md"]
    shared = project / ".agents/skills/speckit-pipeline"
    qoder = project / ".qoder/skills/speckit-pipeline"
    assert (shared / "agents/openai.yaml").read_bytes() == (package / "agents/openai.yaml").read_bytes()
    if shutil.which("codex"):
        for _ in range(2):
            subprocess.run(install + [project], env=env, check=True, timeout=30)
        settings = (home / "config.toml").read_text()
        assert settings.count(str(shared / "SKILL.md")) == 1
        assert "enabled = false" in settings and str(qoder) not in settings
    for folder in (shared, qoder):
        assert list(folder.rglob("SKILL.md")) == [folder / "SKILL.md"]
    print("Discovery tests passed")

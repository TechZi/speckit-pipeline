"""Read-only project and host discovery. No stage execution or integration switching."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def read(path):
    return path.read_text(encoding="utf-8-sig")


def data(path):
    obj = json.loads(read(path))
    if not isinstance(obj, dict):
        raise ValueError(f"expected object in {path}")
    return obj


def specify(root, *args):
    try:
        result = subprocess.run(["specify", *args, "--json"], cwd=root,
                                stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=15, check=True)
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def feature_dir(root, value=None):
    pointer = root / ".specify/feature.json"
    if value is None:
        value = os.getenv("SPECIFY_FEATURE_DIRECTORY")
    if not value:
        obj = data(pointer) if pointer.exists() else {}
        value = obj.get("feature_directory")
        if "feature_directory" not in obj and isinstance(obj.get("feature"), str) and re.fullmatch(r"[\w-][\w.-]*", obj["feature"]):
            value = "specs/" + obj["feature"]
        if not pointer.exists() and (root / "specs").is_dir():
            candidates = [p for p in (root / "specs").glob("*/spec.md") if p.is_file()]
            if len(candidates) == 1:
                value = str(candidates[0].parent)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing feature_directory")
    path = (root / value).resolve()
    if root not in path.parents or not path.is_dir():
        raise ValueError(f"invalid feature directory: {value}")
    return path


def stage_file(root, adapter, stage):
    path = root / adapter["stageArtifact"].format(stage=stage)
    if not path.exists() and "legacy" in adapter:
        legacy = root / adapter["legacy"]["stageArtifact"].format(stage=stage)
        if legacy.exists():
            return legacy
    return path


def metadata(path):
    text = read(path)
    parts = re.split(r"(?m)^---[ \t]*$", text, maxsplit=2)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError(f"invalid frontmatter: {path}")
    names = re.findall(r"(?m)^name:[ \t]*([^\n#]+)", parts[1])
    if path.name == "SKILL.md" and (len(names) != 1 or names[0].strip().strip("'\"") != path.parent.name):
        raise ValueError(f"invalid skill name: {path}")
    version = re.search(r"(?m)^[ \t]+version:[ \t]*['\"]?([\w.+-]+)", parts[1])
    return text, version.group(1) if version else "unknown"


def project_inventory(root):
    return specify(root, "artifact", "list") if (root / ".specify/integration.json").exists() else None


def definition(root, core, host, inventory=...):
    """Keep the effective command layers, plus the actual local fallback inputs."""
    adapters = data(core / "adapters.json")
    adapter = adapters["tools"]["codex" if host == "unknown" else host]
    files = {}
    for stage in adapters["stages"]:
        path = stage_file(root, adapter, stage)
        if path.is_file():
            metadata(path)
            files[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    if inventory is ...:
        inventory = project_inventory(root)
    layers = {}
    for item in inventory if isinstance(inventory, list) else []:
        if item.get("kind") in ("command", "hook", "template", "script"):
            layers[item["id"]] = [layer for layer in item.get("stack", []) if layer.get("active")]
    for path in [core / f for f in ("pipeline.md", "adapters.json", "next-stage.sh", "run.py",
                                    "project.py", "state-schema.json")] + [root / ".specify/extensions.yml"]:
        if path.is_file():
            files[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    rules = core / "gating-rules.md"
    if not rules.exists():
        rules = core.parent / "references/gating-rules.md"
    if rules.is_file():
        files[str(rules)] = hashlib.sha256(rules.read_bytes()).hexdigest()
    return {"pipeline": adapters["version"], "host": host, "files": files,
            "layers": layers, "resolution": "artifact" if layers else "files"}


def doctor(root, version, files, hosts):
    errors = []
    core = root / ".specify/pipeline"
    if not (root / ".specify").is_dir():
        errors.append("missing: .specify")
    if not hosts:
        errors.append("missing: no speckit-pipeline wrappers installed")
    print("installed wrappers:", *hosts)
    for name in files.split() + ["config.json"]:
        path = core / name
        if not path.is_file() or not path.stat().st_size:
            errors.append(f"missing: .specify/pipeline/{name}")
    for path in core.glob("*.new"):
        errors.append(f"pending upgrade: {path}")
    expected = data(Path(__file__).with_name("adapters.json"))
    if not errors:
        installed = data(core / "adapters.json")
        config = data(core / "config.json")
        schema = data(core / "state-schema.json")
        target = data(Path(__file__).with_name("state-schema.json"))
        print("pipeline:", version, "project:", config.get("version"))
        if (config.get("version") != version or installed.get("version") != version
                or schema["properties"]["schemaVersion"] != target["properties"]["schemaVersion"]
                or not read(core / "pipeline.md").startswith("# Speckit Pipeline Core v" + version + "\n")):
            errors.append(f"incompatible: use the matching Pipeline {version} checkout and rerun doctor")
        if (core / "run.py").read_bytes() != Path(__file__).with_name("run.py").read_bytes():
            errors.append(f"incompatible: run.py differs from Pipeline {version}, restore the matching runner")
        if installed != expected:
            errors.append("incompatible: project adapter definitions differ")
    official = (root / ".specify/integration.json").exists()
    cli = specify(root, "version")
    cli_version = (cli or {}).get("cli_version", "unknown")
    print("Spec Kit CLI:", cli_version)
    options = root / ".specify/init-options.json"
    if options.is_file():
        project_version = data(options).get("speckit_version", "unknown")
        print("Spec Kit project:", project_version)
        if project_version not in ("unknown", cli_version):
            print("warning: project and CLI versions differ")
    if official:
        status = specify(root, "integration", "status")
        if not status:
            print("warning: no integration status JSON, checking files only")
        else:
            print("integration:", status.get("status"), "default:", status.get("default_integration"))
            for key in ("missing_managed_files", "invalid_manifest_paths", "unchecked_manifests"):
                if status.get(key):
                    errors.append(f"incompatible: {key}={status[key]}")
            if status.get("modified_managed_files"):
                print("warning: modified managed files:", status["modified_managed_files"])
            if status.get("status") in ("error", "failed"):
                errors.append("incompatible: official integration status")
    if (root / ".specify/feature.json").exists() or os.getenv("SPECIFY_FEATURE_DIRECTORY"):
        feature = feature_dir(root)
        print("feature:", feature)
        state_file = feature / ".speckit-pipeline-state.json"
        if state_file.is_file():
            state = data(state_file)
            print("state:", state.get("schemaVersion"), state.get("nextStage"))
            if state.get("schemaVersion") != data(Path(__file__).with_name("state-schema.json"))["properties"]["schemaVersion"]["const"]:
                print("warning: review state migration on resume")
    if set(hosts) & {"codex", "agy"}:
        ui = root / ".agents/skills/speckit-pipeline/agents/openai.yaml"
        if Path(str(ui) + ".new").exists():
            errors.append(f"pending upgrade: {ui}.new")
        if not ui.is_file() or not re.search(r"""(?m)^\s*display_name:\s*["']?Spec Kit Pipeline["']?\s*$""", read(ui)):
            errors.append(f"incompatible: check display name in {ui}")
    for host in hosts:
        adapter = expected["tools"][host]
        entry = root / adapter["entry"]
        if Path(str(entry) + ".new").exists():
            errors.append(f"pending upgrade: {entry}.new")
        try:
            text, _ = metadata(entry)
            if host in ("codex", "agy"):
                if "host: codex or agy" not in text:
                    errors.append("incompatible: shared entry")
                print(f"{host}: {adapter['invoke']}")
        except ValueError as exc:
            errors.append(f"incompatible: {exc}")
        versions = set()
        for stage in expected["stages"]:
            if stage == "constitution":
                continue
            path = stage_file(root, adapter, stage)
            label = f"{host} stage artifact {path.relative_to(root)}"
            if not path.is_file() or not path.stat().st_size:
                errors.append(f"missing: {label}")
                continue
            try:
                text, source = metadata(path)
            except ValueError as exc:
                errors.append(f"incompatible: {exc}")
                continue
            versions.add(source)
            print(f"ok: {label}")
            foreign = {"codex": "/", "agy": "[$]"}.get(host)
            if foreign and re.search(r"(?<![\w./])" + foreign + r"speckit-[a-z]", text):
                print(f"fallback: {host} read {path.name} and map references")
        print(host, "Skill versions:", sorted(versions))
        if versions - {cli_version, "unknown"} or len(versions) > 1:
            print("warning: stage versions differ, inspect integration upgrade")
    for error in errors:
        print(error)
    return int(bool(errors))


if __name__ == "__main__":
    try:
        sys.exit(doctor(Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3], sys.argv[4:]))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(f"incompatible: {exc}")

import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_script(name, *arguments):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / name), *arguments],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )


def test_source_package_uses_tracked_whitelist_and_checksum(tmp_path):
    result = run_script("build_release.py", "--output-dir", str(tmp_path))
    archive_path = Path(result.stdout.splitlines()[0])
    checksum_path = Path(result.stdout.splitlines()[1])

    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    package_root = f"CycloidGearDesigner-v{version}"
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        manifest = archive.read(f"{package_root}/MANIFEST.txt").decode("utf-8")

    assert f"{package_root}/app.py" in names
    assert f"{package_root}/LICENSE" in names
    assert not any(name.endswith(".streamlit/credentials.toml") for name in names)
    assert not any("/.github/" in name for name in names)
    assert "app.py" in manifest

    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    assert checksum_path.read_text(encoding="utf-8") == (
        f"{digest}  {archive_path.name}\n"
    )


def test_release_notes_match_project_version(tmp_path):
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    output = tmp_path / "release-notes.md"
    run_script("release_notes.py", "--output", str(output))
    notes = output.read_text(encoding="utf-8")

    assert notes.startswith(f"# CycloidGear Designer v{version}")
    assert "## 安装与升级 / Installation and upgrade" in notes
    assert "SHA-256" in notes

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_PREFIXES = (".github/",)
FORBIDDEN_NAMES = {
    ".env",
    "credentials.toml",
    "id_rsa",
    "id_ed25519",
    "secrets.toml",
}
FORBIDDEN_SUFFIXES = {".key", ".pem", ".p12", ".pfx", ".log"}
REQUIRED_FILES = {
    "LICENSE",
    "README.md",
    "README_EN.md",
    "THIRD_PARTY_NOTICES.md",
    "VERSION",
    "app.py",
    "requirements.txt",
}
TEXT_SUFFIXES = {
    ".bat",
    ".cfg",
    ".csv",
    ".json",
    ".md",
    ".ps1",
    ".py",
    ".toml",
    ".txt",
    ".yml",
    ".yaml",
}
SENSITIVE_PATTERNS = {
    "private key": re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
    ),
    "GitHub token": re.compile(
        r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    ),
    "user-specific path": re.compile(r"(?i)[A-Z]:[\\/]Users[\\/]"),
    "local workspace path": re.compile(r"(?i)D:[\\/]qoder project"),
}


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return [Path(item.decode("utf-8")) for item in result.stdout.split(b"\0") if item]


def validate(relative: Path) -> None:
    normalized = relative.as_posix()
    if normalized.startswith(EXCLUDED_PREFIXES):
        return
    if relative.name in FORBIDDEN_NAMES or relative.suffix.lower() in FORBIDDEN_SUFFIXES:
        raise ValueError(f"Refusing to package sensitive or generated file: {normalized}")
    if not (ROOT / relative).is_file():
        raise FileNotFoundError(f"Tracked file is missing: {normalized}")


def validate_content(relative: Path) -> None:
    if relative.suffix.lower() not in TEXT_SUFFIXES:
        return
    text = (ROOT / relative).read_text(encoding="utf-8", errors="replace")
    for label, pattern in SENSITIVE_PATTERNS.items():
        if pattern.search(text):
            raise ValueError(f"Refusing to package {label} in {relative.as_posix()}")


def build(output_dir: Path) -> tuple[Path, Path]:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if not version:
        raise ValueError("VERSION is empty")

    files = []
    for relative in tracked_files():
        if relative.as_posix().startswith(EXCLUDED_PREFIXES):
            continue
        validate(relative)
        validate_content(relative)
        files.append(relative)
    files = sorted(set(files), key=lambda path: path.as_posix())

    missing = sorted(REQUIRED_FILES - {path.as_posix() for path in files})
    if missing:
        raise ValueError(f"Required release files are not tracked: {', '.join(missing)}")

    output_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"CycloidGearDesigner-v{version}-source.zip"
    archive_path = output_dir / archive_name
    package_root = f"CycloidGearDesigner-v{version}"
    manifest = "\n".join(path.as_posix() for path in files) + "\n"

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative in files:
            info = zipfile.ZipInfo(
                f"{package_root}/{relative.as_posix()}",
                date_time=(2026, 1, 1, 0, 0, 0),
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, (ROOT / relative).read_bytes())
        manifest_info = zipfile.ZipInfo(
            f"{package_root}/MANIFEST.txt",
            date_time=(2026, 1, 1, 0, 0, 0),
        )
        manifest_info.compress_type = zipfile.ZIP_DEFLATED
        manifest_info.external_attr = 0o644 << 16
        archive.writestr(manifest_info, manifest.encode("utf-8"))

    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    checksum_path = output_dir / f"{archive_name}.sha256"
    checksum_path.write_text(f"{digest}  {archive_name}\n", encoding="utf-8", newline="\n")
    return archive_path, checksum_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    archive_path, checksum_path = build(args.output_dir.resolve())
    print(archive_path)
    print(checksum_path)


if __name__ == "__main__":
    main()

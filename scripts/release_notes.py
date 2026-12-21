from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def release_section(changelog: str, version: str) -> str:
    pattern = re.compile(
        rf"^## \[{re.escape(version)}\][^\n]*\n(?P<body>.*?)(?=^## \[|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(changelog)
    if match is None:
        raise ValueError(f"CHANGELOG.md has no section for version {version}")
    return match.group("body").strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    section = release_section(changelog, version)
    notes = f"""# CycloidGear Designer v{version}

{section}

## 安装与升级 / Installation and upgrade

下载源码包或克隆仓库，创建虚拟环境，安装 `requirements.txt`，然后运行
`python -m streamlit run app.py`。Windows 用户也可以运行 `start.bat`。

Download the source archive or clone the repository, create a virtual environment,
install `requirements.txt`, and run `python -m streamlit run app.py`. Windows users
can also run `start.bat`.

请使用随附的 `.sha256` 文件校验源码包的 SHA-256 完整性。

Use the included `.sha256` file to verify the source archive.
"""
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(notes, encoding="utf-8", newline="\n")
    print(output)


if __name__ == "__main__":
    main()

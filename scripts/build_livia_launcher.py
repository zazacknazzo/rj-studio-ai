#!/usr/bin/env python3
"""Build the existing local Mac launcher with an explicit supported deployment target.

The generated bundle contains local paths, never environment values or credentials.
It does not activate automation or modify the preserved provider session.
"""

import argparse
import platform
import plistlib
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Construir Lívia Operação.app neste Mac")
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--runtime-source", type=Path, required=True)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != "Darwin" or platform.machine() not in {"arm64", "x86_64"}:
        parser.error("A construção requer macOS arm64 ou x86_64.")
    repo, runtime = (p.resolve() for p in (args.repo, args.runtime_source))
    # Keep the virtualenv entrypoint: resolving its symlink selects base Python
    # and loses the project's installed dependencies.
    python = args.python.absolute()
    if not (repo / "src/rj_studio_ai/console_launcher.py").is_file() or not python.is_file():
        parser.error("Checkout ou Python indisponível; nenhuma sessão foi alterada.")
    app = args.output.resolve() / "Lívia Operação.app"
    contents = app / "Contents"
    binary = contents / "MacOS/Livia-Operacao"
    binary.parent.mkdir(parents=True, exist_ok=True)
    info = {
        "CFBundleDisplayName": "Lívia Operação",
        "CFBundleName": "Lívia Operação",
        "CFBundleExecutable": binary.name,
        "CFBundleIdentifier": "br.com.rjstudio.livia.operations",
        "CFBundlePackageType": "APPL",
        "CFBundleVersion": "2",
        "CFBundleShortVersionString": "1.1",
        "LSMinimumSystemVersion": "13.0",
        "LSUIElement": True,
        "NSHighResolutionCapable": True,
        "NSDocumentsFolderUsageDescription": "Abrir o painel local da Lívia.",
        "LiviaPython": str(python),
        "LiviaRepository": str(repo),
        "LiviaRuntimeSource": str(runtime),
    }
    with (contents / "Info.plist").open("wb") as f:
        plistlib.dump(info, f)
    subprocess.run(
        [
            "xcrun",
            "swiftc",
            "-target",
            platform.machine() + "-apple-macosx13.0",
            "-O",
            str(repo / "scripts/livia-launcher.swift"),
            "-o",
            str(binary),
        ],
        check=True,
    )
    subprocess.run(["codesign", "--force", "--sign", "-", str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
    print(app)


if __name__ == "__main__":
    main()

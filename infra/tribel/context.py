"""Produce a small build context from a Git object without importing project code."""

import ast
import re
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath


def git(*args):
    return subprocess.check_output(["git", *args])


def payload(revision):
    """No knowledge exports, example companies, videos, dot files or local keys."""
    data = git("show", revision + ":src/rj_studio_ai/tribel/surface.py")
    scripts = {
        statement.targets[0].id: ast.literal_eval(statement.value)
        for statement in ast.parse(data).body
        if isinstance(statement, ast.Assign)
        and isinstance(statement.targets[0], ast.Name)
        and statement.targets[0].id in ("SHARED", "TRIBEL")
    }
    files = {"infra/tribel/" + f for f in ("Dockerfile", "linux-amd64.lock")}
    files.update("preview/pilot/" + name for name in scripts["SHARED"].split())
    files.update("preview/tribel/" + name for name in scripts["TRIBEL"].split())
    files.update(
        "preview/tribel/" + name
        for name in (
            "manifest.webmanifest",
            "sw.js",
            "index.html",
            "google.html",
            "offline.html",
        )
    )
    tree = git("ls-tree", "-r", "--name-only", revision, "src/rj_studio_ai").decode().splitlines()
    files.update(s for s in tree if s.endswith((".sql", ".py")))
    if not all(
        name == "infra/tribel/Dockerfile"
        or re.fullmatch(r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*\.[a-z0-9]+", name)
        for name in files
    ):
        raise ValueError("Invalid path in package")
    return files


def create(revision, dest):
    if not re.fullmatch("[a-f0-9]{40}", revision) or not dest.is_absolute():
        raise ValueError("Expected a commit and an absolute output path")
    files = payload(revision)
    dest.mkdir(mode=0o700)
    with (
        subprocess.Popen(
            ["git", "archive", "--format=tar", revision, "--", *sorted(files)],
            stdout=subprocess.PIPE,
        ) as proc,
        tarfile.open(mode="r|", fileobj=proc.stdout) as tar,
    ):
        for item in tar:
            if item.isdir():
                continue
            if not item.isreg() or item.name not in files:
                raise ValueError("Unexpected file")
            path = PurePosixPath(item.name)
            target = (
                dest / path.name if path.parent == PurePosixPath("infra/tribel") else dest / path
            )
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(tar.extractfile(item).read())
            target.chmod(0o644)
            files.remove(item.name)
    if files or proc.returncode:
        raise ValueError("Incomplete archive")


if __name__ == "__main__":
    create(sys.argv[1], Path(sys.argv[2]))

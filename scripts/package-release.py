#!/usr/bin/env python3
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Package selected public source, never the live working directory."""
import argparse
import hashlib
import re
import stat
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP_FILES = {
    "README.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "MODIFICATIONS.md", "CONTRIBUTING.md",
    ".gitignore", ".gitattributes", "config.json", "01-准备.command", "02-检查USB.command",
    "03-开始香港定位.command", "04-停止定位.command", "05-确认恢复.command", "打开WatchOpen.command",
}
TOP_DIRS = {"scripts", "tests", "ui", "vendor", "WatchOpen.app", ".github"}
IGNORE_PARTS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".venv", ".runtime", "logs"}
FORBIDDEN_SUFFIXES = {".apk", ".pk8", ".p7b", ".p12", ".pfx", ".pem", ".key", ".pyc", ".zip", ".gz"}
PRIVATE_PEM = re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----\r?\n[A-Za-z0-9+/=\r\n]{20,}-----END (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----")
TOKEN = re.compile(rb"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")


def selected_files(root):
    selected = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if relative.parts[0] not in TOP_DIRS and str(relative) not in TOP_FILES:
            continue
        if any(part in IGNORE_PARTS for part in relative.parts):
            continue
        if path.name in {".DS_Store"} or path.name.startswith("._"):
            continue
        if path.is_symlink():
            raise ValueError("Source symlink refused: " + str(relative))
        if not path.is_file():
            continue
        if path.suffix.lower() in FORBIDDEN_SUFFIXES:
            raise ValueError("Private or binary file refused: " + str(relative))
        data = path.read_bytes()
        if PRIVATE_PEM.search(data) or TOKEN.search(data):
            raise ValueError("Possible private material refused: " + str(relative))
        selected.append(path)
    if not (root / "LICENSE").is_file() or not (root / "README.md").is_file():
        raise ValueError("LICENSE and README.md are required")
    return selected


def package(root, output):
    paths = selected_files(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".zip.part")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in paths:
                entry = zipfile.ZipInfo("watchopen/" + path.relative_to(root).as_posix(), (2026, 12, 13, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | (path.stat().st_mode & 0o777)) << 16
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, path.read_bytes())
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(output.suffix + ".sha256").write_text(digest + "  " + output.name + "\n")
    return len(paths), digest


def git_stage(root):
    paths = selected_files(root)
    top = subprocess.check_output(["git", "-C", str(root), "rev-parse", "--show-toplevel"], text=True).strip()
    if Path(top).resolve() != root.resolve():
        raise ValueError("Refusing to stage into a parent or unrelated repository")
    allowed = {str(path.relative_to(root)) for path in paths}
    pending = subprocess.check_output(["git", "-C", str(root), "diff", "--cached", "--name-only", "-z"])
    staged = {name.decode() for name in pending.split(b"\0") if name}
    if not staged.issubset(allowed):
        raise ValueError("Unexpected files are already staged; no commit should be made")
    subprocess.run(["git", "-C", str(root), "add", "--", *sorted(allowed)], check=True)
    print("Staged audited public source only: " + str(len(paths)) + " files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--audit-only", action="store_true")
    mode.add_argument("--git-stage", action="store_true")
    args = parser.parse_args()
    if args.git_stage:
        git_stage(ROOT)
        return
    if args.audit_only:
        print("Public source audit passed: " + str(len(selected_files(ROOT))) + " files")
        return
    output = ROOT / "dist/watchopen-0.1.0-source.zip"
    count, digest = package(ROOT, output)
    print("Public source package: " + str(output))
    print("Source files: " + str(count) + "; SHA-256: " + digest)


if __name__ == "__main__":
    main()

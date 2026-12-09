"""Run both analyzers on one source tree and write their raw artifacts.

Usage: python run_tools.py PROJECT ANALYZE_DIR baseline|injected|fixed
Run this script with pylint and z3-solver installed in its Python environment.
"""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from collections import Counter
from pathlib import Path

from source_contracts import run as verify


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("analyze_dir", type=Path)
    parser.add_argument("version", choices=["baseline", "injected", "fixed"])
    args = parser.parse_args()
    root, target = args.project.resolve(), args.analyze_dir.resolve()
    for tool in ["Pylint", "Z3"]:
        (target / tool).mkdir(parents=True, exist_ok=True)
    flags = [
        "-m", "pylint", "--persistent=no", "--reports=no", "--score=no", "--disable=all",
        "--enable=F,E,W,duplicate-code", "--ignored-checks-for-mixins=", "--output-format=json",
        "campus_market",
    ]
    proc = subprocess.run(
        [sys.executable, *flags], cwd=root, capture_output=True, text=True, check=False,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
    )
    if proc.returncode < 0 or proc.returncode & (1 | 32):
        raise RuntimeError(f"Pylint failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    lint_path = target / "Pylint"
    raw = json.loads(proc.stdout)
    (lint_path / f"{args.version}.raw.json").write_text(proc.stdout, encoding="utf-8")
    files = sorted((root / "campus_market").rglob("*.py"))
    dump(lint_path / f"{args.version}.run.json", {
        "python": platform.python_version(),
        "pylint": importlib.metadata.version("pylint"),
        "astroid": importlib.metadata.version("astroid"),
        "command": ["python", *flags], "PYTHONHASHSEED": "0",
        "exit_code": proc.returncode, "stderr": proc.stderr, "report_count": len(raw),
        "counts_by_symbol": Counter(r["symbol"] for r in raw),
        "files_sha256": {
            p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files
        },
    })
    sys.dont_write_bytecode = True
    dump(target / "Z3" / f"{args.version}.raw.json", verify(root))


if __name__ == "__main__":
    main()

"""Evaluate the Veldra Incident Response Agent on eval/test_set.json.

Usage:
    python eval/evaluate.py
    python eval/evaluate.py --only E01,E06
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SCORE_PY = _REPO_ROOT / "data" / "score.py"
_TEST_SET = _REPO_ROOT / "eval" / "test_set.json"


def main() -> int:
    cmd = [sys.executable, str(_SCORE_PY), "--tasks", str(_TEST_SET), *sys.argv[1:]]
    proc = subprocess.run(cmd, cwd=str(_REPO_ROOT))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())

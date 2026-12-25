"""JSON trace writer for debugging, evaluation, and viva walkthroughs."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
TRACES_DIR = _REPO_ROOT / "traces"


def _safe_filename(session_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", session_id).strip("_")
    return cleaned or "session"


class SessionTrace:
    """Appends structured turn and tool-call records to traces/<session_id>.json."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        TRACES_DIR.mkdir(parents=True, exist_ok=True)
        self.path = TRACES_DIR / f"{_safe_filename(session_id)}.json"
        if self.path.exists():
            try:
                self.data: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self.data = {"session_id": session_id, "turns": []}
        else:
            self.data = {
                "session_id": session_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "turns": [],
            }

    def record_turn(
        self,
        *,
        user: str,
        message: str,
        reply: str,
        tool_calls: list[dict[str, Any]],
        duration_ms: float,
        steps: int,
    ) -> None:
        self.data.setdefault("turns", []).append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "user": user,
                "message": message,
                "reply": reply,
                "steps": steps,
                "duration_ms": round(duration_ms, 1),
                "tool_calls": tool_calls,
            }
        )
        self.path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )

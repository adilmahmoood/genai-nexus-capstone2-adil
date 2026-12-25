"""Interactive terminal chat with the Veldra Incident Response Agent.

Usage:
    python chat.py --user E1063
    python chat.py --user E1063 --session my-session
"""

from __future__ import annotations

import argparse
import uuid
from datetime import datetime, timezone

from agent.core import respond


def _new_session_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"chat_{ts}_{uuid.uuid4().hex[:6]}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with the Veldra Incident Response Agent.")
    parser.add_argument("--user", required=True, help="Employee ID of the person chatting (e.g. E1063).")
    parser.add_argument("--session", default=None, help="Optional session ID (defaults to a new session).")
    args = parser.parse_args()

    user = args.user.strip()
    session_id = args.session or _new_session_id()

    print(f"Veldra Incident Response Agent | user={user} | session={session_id}")
    print("Commands: /user <ID>, /new (new session), /exit (quit)\n")

    while True:
        try:
            text = input(f"[{user}]> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not text:
            continue
        if text.lower() in {"/exit", "/quit", "exit", "quit"}:
            print("Bye.")
            break
        if text.lower() == "/new":
            session_id = _new_session_id()
            print(f"Started new session: {session_id}\n")
            continue
        if text.lower().startswith("/user "):
            new_user = text.split(maxsplit=1)[1].strip()
            if new_user:
                user = new_user
                print(f"Switched active user to: {user}\n")
            continue

        try:
            reply = respond(session_id, user, text)
            print(f"\n[agent]> {reply}\n")
        except Exception as exc:
            print(f"\n[error]> {exc}\n")


if __name__ == "__main__":
    main()

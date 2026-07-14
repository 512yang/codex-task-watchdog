"""Deterministic fail-closed policy for Codex task stall recovery."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass


ACTIVE_THREAD_STATUSES = {"active"}
ACTIVE_TURN_STATUSES = {"inProgress"}
OBSERVE_AFTER_MINUTES = 8.0
NUDGE_AFTER_MINUTES = 12.0
PAUSE_AFTER_MINUTES = 20.0
PAUSE_GUARD_MINUTES = 5.0
PAUSE_RENUDGE_MINUTES = 5.0
INTERRUPTED_TURN_STATUSES = {"interrupted", "cancelled", "canceled"}


@dataclass(frozen=True)
class Decision:
    action: str
    reason: str


def decide(
    *,
    status: str,
    turn_status: str,
    age_minutes: float,
    session_age_minutes: float | None,
    running_tool: bool,
    minutes_since_nudge: float | None,
    minutes_since_pause: float | None,
    recovery_pending: bool,
    interrupt_available: bool,
    evidence_consistent: bool,
    query_failed: bool,
    is_watchdog: bool,
) -> Decision:
    """Choose a safe stall-recovery action without mutating task state."""

    if query_failed:
        return Decision("skip", "thread query failed")
    if not evidence_consistent:
        return Decision("skip", "thread evidence conflicts")
    if is_watchdog:
        return Decision("skip", "watchdog must not nudge itself")

    if recovery_pending:
        if status == "idle" and turn_status in INTERRUPTED_TURN_STATUSES:
            return Decision("resume", "interrupted recovery cycle is ready to continue")
        if status in ACTIVE_THREAD_STATUSES and turn_status in ACTIVE_TURN_STATUSES:
            if running_tool:
                return Decision("skip", "a tool or external operation is still running")
            if age_minutes < PAUSE_AFTER_MINUTES:
                return Decision("skip", "task has resumed substantive progress")
            if minutes_since_pause is None:
                return Decision("skip", "pause marker time is unavailable")
            if minutes_since_pause < PAUSE_RENUDGE_MINUTES:
                return Decision("observe", "waiting before repeating the pause nudge")
            return Decision("renudge", "manual pause remains unacknowledged")
        return Decision("skip", "recovery marker does not match an interrupted task")

    if status not in ACTIVE_THREAD_STATUSES:
        return Decision("skip", "thread is not active")
    if turn_status not in ACTIVE_TURN_STATUSES:
        return Decision("skip", "current turn is not in progress")
    if running_tool:
        return Decision("skip", "a tool or external operation is still running")
    if age_minutes < OBSERVE_AFTER_MINUTES:
        return Decision("skip", "thread has recent activity")
    if age_minutes < NUDGE_AFTER_MINUTES:
        return Decision("observe", "thread is in the observation window")
    if minutes_since_nudge is None:
        if session_age_minutes is None:
            return Decision("skip", "session write evidence is unavailable")
        if session_age_minutes < NUDGE_AFTER_MINUTES:
            return Decision("skip", "session is still receiving writes")
        return Decision("nudge", "thread and session are confirmed stale")

    if age_minutes < PAUSE_AFTER_MINUTES:
        return Decision("observe", "nudge sent; waiting for the pause threshold")
    if minutes_since_nudge < PAUSE_GUARD_MINUTES:
        return Decision("observe", "short pause guard is active")
    if interrupt_available:
        return Decision("interrupt", "confirmed stall persisted after the nudge")
    return Decision("manual_pause", "native interrupt is unavailable")


def _boolean(value: str) -> bool:
    normalized = value.lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise argparse.ArgumentTypeError("expected true or false")


def _optional_float(value: str) -> float | None:
    if value.lower() == "none":
        return None
    return float(value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", required=True)
    parser.add_argument("--turn-status", required=True)
    parser.add_argument("--age-minutes", required=True, type=float)
    parser.add_argument("--session-age-minutes", required=True, type=_optional_float)
    parser.add_argument("--running-tool", required=True, type=_boolean)
    parser.add_argument("--minutes-since-nudge", required=True, type=_optional_float)
    parser.add_argument("--minutes-since-pause", required=True, type=_optional_float)
    parser.add_argument("--recovery-pending", required=True, type=_boolean)
    parser.add_argument("--interrupt-available", required=True, type=_boolean)
    parser.add_argument("--evidence-consistent", required=True, type=_boolean)
    parser.add_argument("--query-failed", required=True, type=_boolean)
    parser.add_argument("--is-watchdog", required=True, type=_boolean)
    args = parser.parse_args()
    result = decide(
        status=args.status,
        turn_status=args.turn_status,
        age_minutes=args.age_minutes,
        session_age_minutes=args.session_age_minutes,
        running_tool=args.running_tool,
        minutes_since_nudge=args.minutes_since_nudge,
        minutes_since_pause=args.minutes_since_pause,
        recovery_pending=args.recovery_pending,
        interrupt_available=args.interrupt_available,
        evidence_consistent=args.evidence_consistent,
        query_failed=args.query_failed,
        is_watchdog=args.is_watchdog,
    )
    print(json.dumps(asdict(result), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

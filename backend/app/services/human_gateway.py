"""
Human-in-the-loop gateway for AgentForge.

Provides structured mechanisms for human oversight, approval, feedback,
and collaborative pair-programming sessions.  Designed to sit between the
agent execution layer and any side-effecting action so that humans can
intervene at configurable control points.

Key components
--------------
- **ApprovalGate** -- configurable gates before dangerous or high-impact actions
- **HumanOverride** -- redirect agent behaviour, change priorities, correct outputs
- **FeedbackCollector** -- collect human quality ratings and feed them back to
  the skill calibrator
- **PairProgrammingSession** -- manage turn-based human-agent collaboration
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Domain types
# ---------------------------------------------------------------------------

class GateAction(str, Enum):
    """Predefined action categories that may require human approval."""

    DEPLOYMENT = "deployment"
    PR_MERGE = "pr_merge"
    BUDGET_EXCEED = "budget_exceed"
    MODEL_ESCALATION = "model_escalation"
    DATA_DELETION = "data_deletion"
    CONFIG_CHANGE = "config_change"
    EXTERNAL_API_CALL = "external_api_call"
    CODE_EXECUTION = "code_execution"


class ApprovalStatus(str, Enum):
    """Lifecycle status of an approval request."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    TIMED_OUT = "timed_out"
    AUTO_APPROVED = "auto_approved"


class OverrideType(str, Enum):
    """Types of human override actions."""

    REDIRECT_TASK = "redirect_task"
    CHANGE_PRIORITY = "change_priority"
    CORRECT_OUTPUT = "correct_output"
    CANCEL_TASK = "cancel_task"
    CHANGE_MODEL = "change_model"


class SessionTurnRole(str, Enum):
    """Who is acting in a pair-programming turn."""

    HUMAN = "human"
    AGENT = "agent"


# ---------------------------------------------------------------------------
# ApprovalGate
# ---------------------------------------------------------------------------

@dataclass
class GateConfig:
    """Configuration for a single approval gate."""

    action: GateAction
    enabled: bool = True
    auto_approve: bool = False
    timeout_seconds: int = 300  # 5 minutes default
    required_approvers: int = 1
    auto_approve_rules: List[Callable[..., bool]] = field(default_factory=list)
    description: str = ""


@dataclass
class ApprovalRequest:
    """A pending (or resolved) approval request."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    action: GateAction = GateAction.DEPLOYMENT
    context: Dict[str, Any] = field(default_factory=dict)
    status: ApprovalStatus = ApprovalStatus.PENDING
    requested_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    rejection_reason: Optional[str] = None


class ApprovalGate:
    """Manage configurable human-approval gates.

    Before high-impact actions the agent calls ``request_approval`` which
    either auto-approves (when rules match) or blocks until a human
    responds or the request times out.

    Usage::

        gate = ApprovalGate()
        gate.configure(GateConfig(action=GateAction.DEPLOYMENT, timeout_seconds=600))
        result = await gate.request_approval(GateAction.DEPLOYMENT, {"env": "prod"})
        if result.status == ApprovalStatus.APPROVED:
            ...
    """

    def __init__(self) -> None:
        self._configs: Dict[GateAction, GateConfig] = {}
        self._pending: Dict[str, ApprovalRequest] = {}
        self._resolved: List[ApprovalRequest] = []
        # Events keyed by request id -- set when a human resolves the request.
        self._events: Dict[str, asyncio.Event] = {}

    # -- Configuration -----------------------------------------------------

    def configure(self, config: GateConfig) -> None:
        """Register or update a gate configuration."""
        self._configs[config.action] = config
        logger.info("Gate configured: %s (auto_approve=%s)", config.action.value, config.auto_approve)

    def configure_many(self, configs: List[GateConfig]) -> None:
        """Register multiple gate configurations at once."""
        for cfg in configs:
            self.configure(cfg)

    def get_config(self, action: GateAction) -> Optional[GateConfig]:
        """Return the config for *action*, or ``None`` if unconfigured."""
        return self._configs.get(action)

    def is_gate_required(self, action: GateAction) -> bool:
        """Check whether a gate is configured and active for *action*."""
        cfg = self._configs.get(action)
        return cfg is not None and cfg.enabled and not cfg.auto_approve

    # -- Approval lifecycle ------------------------------------------------

    async def request_approval(
        self,
        action: GateAction,
        context: Optional[Dict[str, Any]] = None,
    ) -> ApprovalRequest:
        """Request human approval for *action*.

        If the gate is unconfigured, disabled, or auto-approved, this
        returns immediately.  Otherwise it blocks (up to the configured
        timeout) waiting for a human to approve or reject.
        """
        context = context or {}
        cfg = self._configs.get(action)

        request = ApprovalRequest(action=action, context=context)

        # No gate configured -- auto-approve.
        if cfg is None or not cfg.enabled:
            request.status = ApprovalStatus.AUTO_APPROVED
            request.resolved_at = datetime.now(timezone.utc)
            self._resolved.append(request)
            return request

        # Check auto-approve rules.
        if cfg.auto_approve or self._check_auto_rules(cfg, context):
            request.status = ApprovalStatus.AUTO_APPROVED
            request.resolved_at = datetime.now(timezone.utc)
            self._resolved.append(request)
            logger.info("Auto-approved %s (request=%s)", action.value, request.id)
            return request

        # Register pending request and wait.
        self._pending[request.id] = request
        event = asyncio.Event()
        self._events[request.id] = event

        logger.info(
            "Awaiting human approval for %s (request=%s, timeout=%ds)",
            action.value, request.id, cfg.timeout_seconds,
        )

        try:
            await asyncio.wait_for(event.wait(), timeout=cfg.timeout_seconds)
        except asyncio.TimeoutError:
            request.status = ApprovalStatus.TIMED_OUT
            request.resolved_at = datetime.now(timezone.utc)
            logger.warning("Approval timed out for %s (request=%s)", action.value, request.id)

        # Clean up.
        self._pending.pop(request.id, None)
        self._events.pop(request.id, None)
        self._resolved.append(request)

        return request

    def resolve(
        self,
        request_id: str,
        approved: bool,
        *,
        resolved_by: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> Optional[ApprovalRequest]:
        """Resolve a pending approval request (called by the human)."""
        request = self._pending.get(request_id)
        if request is None:
            logger.warning("Cannot resolve request %s -- not found or already resolved.", request_id)
            return None

        request.status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
        request.resolved_at = datetime.now(timezone.utc)
        request.resolved_by = resolved_by
        if not approved:
            request.rejection_reason = reason

        # Wake up the waiting coroutine.
        event = self._events.get(request_id)
        if event:
            event.set()

        logger.info(
            "Request %s %s by %s. reason=%s",
            request_id, request.status.value, resolved_by, reason,
        )
        return request

    # -- Query -------------------------------------------------------------

    def get_pending(self) -> List[ApprovalRequest]:
        """Return all currently pending requests."""
        return list(self._pending.values())

    def get_history(self, limit: int = 50) -> List[ApprovalRequest]:
        """Return recent resolved requests."""
        return list(reversed(self._resolved[-limit:]))

    # -- Internal ----------------------------------------------------------

    @staticmethod
    def _check_auto_rules(cfg: GateConfig, context: Dict[str, Any]) -> bool:
        """Evaluate auto-approve rules.  All rules must return True."""
        if not cfg.auto_approve_rules:
            return False
        try:
            return all(rule(context) for rule in cfg.auto_approve_rules)
        except Exception:
            logger.exception("Auto-approve rule evaluation failed.")
            return False


# ---------------------------------------------------------------------------
# HumanOverride
# ---------------------------------------------------------------------------

@dataclass
class OverrideAction:
    """A recorded human override."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    override_type: OverrideType = OverrideType.REDIRECT_TASK
    task_id: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)
    reason: Optional[str] = None
    issued_by: Optional[str] = None
    issued_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    applied: bool = False


class HumanOverride:
    """Allow humans to redirect agent behaviour mid-flight.

    Overrides are enqueued and consumed by the agent at its next checkpoint.
    """

    def __init__(self) -> None:
        self._queue: List[OverrideAction] = []
        self._history: List[OverrideAction] = []
        self._listeners: List[Callable[[OverrideAction], Any]] = []

    def register_listener(self, callback: Callable[[OverrideAction], Any]) -> None:
        """Register a callback invoked whenever an override is issued."""
        self._listeners.append(callback)

    def issue(
        self,
        override_type: OverrideType,
        *,
        task_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        reason: Optional[str] = None,
        issued_by: Optional[str] = None,
    ) -> OverrideAction:
        """Issue a new human override."""
        action = OverrideAction(
            override_type=override_type,
            task_id=task_id,
            payload=payload or {},
            reason=reason,
            issued_by=issued_by,
        )
        self._queue.append(action)

        for listener in self._listeners:
            try:
                listener(action)
            except Exception:
                logger.exception("Override listener failed.")

        logger.info(
            "Override issued: type=%s task=%s by=%s reason=%s",
            override_type.value, task_id, issued_by, reason,
        )
        return action

    def consume_next(self) -> Optional[OverrideAction]:
        """Pop the next pending override (FIFO). Returns None if empty."""
        if not self._queue:
            return None
        action = self._queue.pop(0)
        action.applied = True
        self._history.append(action)
        return action

    def consume_all(self) -> List[OverrideAction]:
        """Pop all pending overrides."""
        actions = list(self._queue)
        for a in actions:
            a.applied = True
        self._history.extend(actions)
        self._queue.clear()
        return actions

    def peek(self) -> Optional[OverrideAction]:
        """Inspect the next override without consuming it."""
        return self._queue[0] if self._queue else None

    @property
    def pending_count(self) -> int:
        return len(self._queue)

    def get_history(self, limit: int = 50) -> List[OverrideAction]:
        return list(reversed(self._history[-limit:]))


# ---------------------------------------------------------------------------
# FeedbackCollector
# ---------------------------------------------------------------------------

@dataclass
class FeedbackEntry:
    """A single human feedback rating."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    task_id: Optional[str] = None
    model_name: Optional[str] = None
    skill_name: Optional[str] = None
    rating: int = 3  # 1-5 scale
    comment: Optional[str] = None
    submitted_by: Optional[str] = None
    submitted_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class FeedbackCollector:
    """Collect human quality ratings on agent outputs and feed them back
    to the skill calibrator.

    Usage::

        collector = FeedbackCollector(on_feedback=my_calibrator_callback)
        collector.submit(FeedbackEntry(task_id="t1", model_name="sonnet", rating=4))
    """

    def __init__(
        self,
        on_feedback: Optional[Callable[[FeedbackEntry], Any]] = None,
    ) -> None:
        self._entries: List[FeedbackEntry] = []
        self._on_feedback = on_feedback

    def submit(self, entry: FeedbackEntry) -> FeedbackEntry:
        """Submit a feedback entry.

        If an ``on_feedback`` callback is registered (typically the live
        calibrator), it is invoked synchronously.
        """
        if entry.rating < 1 or entry.rating > 5:
            raise ValueError(f"Rating must be 1-5, got {entry.rating}")

        self._entries.append(entry)

        if self._on_feedback:
            try:
                self._on_feedback(entry)
            except Exception:
                logger.exception("Feedback callback failed.")

        logger.info(
            "Feedback submitted: task=%s model=%s rating=%d by=%s",
            entry.task_id, entry.model_name, entry.rating, entry.submitted_by,
        )
        return entry

    def get_entries(
        self,
        *,
        task_id: Optional[str] = None,
        model_name: Optional[str] = None,
        limit: int = 100,
    ) -> List[FeedbackEntry]:
        """Query stored feedback entries with optional filters."""
        results = self._entries
        if task_id is not None:
            results = [e for e in results if e.task_id == task_id]
        if model_name is not None:
            results = [e for e in results if e.model_name == model_name]
        return list(reversed(results[-limit:]))

    def average_rating(self, *, model_name: Optional[str] = None) -> Optional[float]:
        """Compute the average rating, optionally filtered by model."""
        entries = self._entries
        if model_name:
            entries = [e for e in entries if e.model_name == model_name]
        if not entries:
            return None
        return sum(e.rating for e in entries) / len(entries)

    @property
    def total_entries(self) -> int:
        return len(self._entries)

    def rating_to_quality(self, rating: int) -> float:
        """Convert a 1-5 human rating to a 0.0-1.0 quality score.

        Useful for feeding back into the skill calibrator's
        ``record_outcome(quality_rating=...)`` parameter.
        """
        return max(0.0, min(1.0, (rating - 1) / 4.0))


# ---------------------------------------------------------------------------
# PairProgrammingSession
# ---------------------------------------------------------------------------

@dataclass
class SessionTurn:
    """A single turn in a pair-programming session."""

    role: SessionTurnRole
    content: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SessionConfig:
    """Configuration for a pair-programming session."""

    max_turns: int = 50
    turn_timeout_seconds: int = 600
    auto_save: bool = True
    initial_context: Optional[str] = None


class PairProgrammingSession:
    """Manage a collaborative session where human and agent alternate turns.

    The session maintains a full conversation log and enforces turn-taking
    order. Either party can end the session at any time.

    Usage::

        session = PairProgrammingSession(config=SessionConfig(max_turns=20))
        session.start(initial_context="Let's implement the auth module.")
        session.add_turn(SessionTurnRole.HUMAN, "Start with the data model.")
        session.add_turn(SessionTurnRole.AGENT, "Here's the User model: ...")
        summary = session.end()
    """

    def __init__(self, config: Optional[SessionConfig] = None) -> None:
        self._config = config or SessionConfig()
        self._id: str = uuid.uuid4().hex[:12]
        self._turns: List[SessionTurn] = []
        self._started_at: Optional[datetime] = None
        self._ended_at: Optional[datetime] = None
        self._active: bool = False

    # -- Properties --------------------------------------------------------

    @property
    def session_id(self) -> str:
        return self._id

    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def turn_count(self) -> int:
        return len(self._turns)

    @property
    def current_role(self) -> SessionTurnRole:
        """Return whose turn it is next (alternates, starting with HUMAN)."""
        if not self._turns:
            return SessionTurnRole.HUMAN
        last = self._turns[-1].role
        return (
            SessionTurnRole.AGENT
            if last == SessionTurnRole.HUMAN
            else SessionTurnRole.HUMAN
        )

    @property
    def turns(self) -> List[SessionTurn]:
        return list(self._turns)

    # -- Lifecycle ---------------------------------------------------------

    def start(self, initial_context: Optional[str] = None) -> None:
        """Begin the pair-programming session."""
        if self._active:
            raise RuntimeError("Session is already active.")

        self._started_at = datetime.now(timezone.utc)
        self._active = True

        context = initial_context or self._config.initial_context
        if context:
            self._turns.append(SessionTurn(
                role=SessionTurnRole.HUMAN,
                content=context,
                metadata={"type": "initial_context"},
            ))

        logger.info("Pair-programming session %s started.", self._id)

    def add_turn(
        self,
        role: SessionTurnRole,
        content: str,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> SessionTurn:
        """Add a turn to the session.

        Raises ``RuntimeError`` if the session is not active or the maximum
        number of turns has been reached.
        """
        if not self._active:
            raise RuntimeError("Session is not active.")

        if len(self._turns) >= self._config.max_turns:
            raise RuntimeError(
                f"Maximum turns ({self._config.max_turns}) reached. End the session."
            )

        turn = SessionTurn(
            role=role,
            content=content,
            metadata=metadata or {},
        )
        self._turns.append(turn)

        logger.debug(
            "Session %s: %s turn added (%d/%d)",
            self._id, role.value, len(self._turns), self._config.max_turns,
        )
        return turn

    def end(self) -> Dict[str, Any]:
        """End the session and return a summary."""
        if not self._active:
            raise RuntimeError("Session is not active.")

        self._ended_at = datetime.now(timezone.utc)
        self._active = False

        duration = (
            (self._ended_at - self._started_at).total_seconds()
            if self._started_at
            else 0.0
        )

        human_turns = sum(1 for t in self._turns if t.role == SessionTurnRole.HUMAN)
        agent_turns = sum(1 for t in self._turns if t.role == SessionTurnRole.AGENT)

        summary = {
            "session_id": self._id,
            "started_at": self._started_at.isoformat() if self._started_at else None,
            "ended_at": self._ended_at.isoformat(),
            "duration_seconds": round(duration, 1),
            "total_turns": len(self._turns),
            "human_turns": human_turns,
            "agent_turns": agent_turns,
        }

        logger.info(
            "Session %s ended. %d turns in %.0fs.",
            self._id, len(self._turns), duration,
        )
        return summary

    def get_context_window(self, last_n: int = 10) -> List[SessionTurn]:
        """Return the most recent *last_n* turns for use as LLM context."""
        return self._turns[-last_n:]

    def get_full_transcript(self) -> str:
        """Return a formatted transcript of the entire session."""
        lines: List[str] = []
        for i, turn in enumerate(self._turns, 1):
            role_label = "HUMAN" if turn.role == SessionTurnRole.HUMAN else "AGENT"
            lines.append(f"[{i}] {role_label} ({turn.timestamp.strftime('%H:%M:%S')}):")
            lines.append(turn.content)
            lines.append("")
        return "\n".join(lines)

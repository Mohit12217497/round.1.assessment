from __future__ import annotations

import random
from typing import Any, Dict, List, Optional
from uuid import uuid4

from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import EnvironmentMetadata, State

from ..graders import grade_task
from ..models import SupportDeskAction, SupportDeskObservation
from ..tasks import TaskSpec, get_task, initial_workspace, list_task_ids


VALID_PRIORITIES = {"low", "medium", "high", "critical"}
VALID_CATEGORIES = {"billing", "technical", "general"}
VALID_QUEUES = {"billing_queue", "tech_queue", "general_queue"}

MAX_STEPS_DEFAULT = 60


class SupportDeskEnvironment(Environment[SupportDeskAction, SupportDeskObservation, State]):
    SUPPORTS_CONCURRENT_SESSIONS: bool = True

    def __init__(self) -> None:
        super().__init__()
        self._rng = random.Random(0)
        self._state: State = State(episode_id=str(uuid4()), step_count=0)
        self._workspace: Dict[str, Any] = {}
        self._task: TaskSpec | None = None
        self._task_id: str = list_task_ids()[0]
        self._noop_streak = 0
        self._shaping_credit: Dict[str, float] = {}
        self._max_steps = MAX_STEPS_DEFAULT
        self._finished = False

    def get_metadata(self) -> EnvironmentMetadata:
        return EnvironmentMetadata(
            name="support_desk_triage",
            description="Support queue triage (priority, routing, SLA, duplicates)",
            version="0.1.0",
        )

    def reset(
        self,
        seed: Optional[int] = None,
        episode_id: Optional[str] = None,
        task_id: Optional[str] = None,
        max_steps: Optional[int] = None,
        **kwargs: Any,
    ) -> SupportDeskObservation:
        self._reset_rubric()
        sid = episode_id or str(uuid4())
        self._state = State(episode_id=sid, step_count=0)
        if seed is not None:
            self._rng = random.Random(seed)
        tid = task_id or self._task_id
        if tid not in list_task_ids():
            tid = list_task_ids()[0]
        self._task_id = tid
        self._task = get_task(tid)
        self._workspace = initial_workspace(self._task)
        self._noop_streak = 0
        self._shaping_credit = {}
        self._max_steps = int(max_steps) if max_steps is not None else MAX_STEPS_DEFAULT
        self._finished = False

        return SupportDeskObservation(
            screen=self._render_list(),
            mission=self._task.mission,
            task_id=self._task.task_id,
            difficulty=self._task.difficulty,
            progress_summary="Episode started. Use list_tickets or open_ticket.",
            done=False,
            reward=0.0,
            metadata={"episode_id": sid, "task_id": tid},
        )

    def step(self, action: SupportDeskAction, **kwargs: Any) -> SupportDeskObservation:
        if self._finished:
            return self._obs_terminal("Episode already finished; call reset().")

        self._state.step_count += 1
        err: Optional[str] = None
        hint: Optional[str] = None
        reward = 0.0

        cmd = (action.command or "").strip().lower()
        if cmd == "noop":
            self._noop_streak += 1
            reward = -0.02 if self._noop_streak > 4 else -0.005
            screen = self._render_list()
            summary = self._progress_line()
            return SupportDeskObservation(
                screen=screen,
                mission=self._task.mission if self._task else "",
                task_id=self._task_id,
                difficulty=self._task.difficulty if self._task else "easy",
                last_error=None,
                hint="Prefer concrete commands over noop when you know the next edit.",
                progress_summary=summary,
                done=False,
                reward=reward,
                metadata={"noop_streak": self._noop_streak},
            )

        self._noop_streak = 0

        if cmd == "list_tickets":
            reward = 0.02
            screen = self._render_list()
        elif cmd == "open_ticket":
            tid = _tid(action.ticket_id)
            reward, err = self._open_ticket(tid)
            screen = self._render_detail(tid) if not err else self._render_list()
        elif cmd == "set_priority":
            reward, err = self._set_field("priority", action, VALID_PRIORITIES)
            screen = self._current_screen(action.ticket_id)
        elif cmd == "set_category":
            reward, err = self._set_field("category", action, VALID_CATEGORIES)
            screen = self._current_screen(action.ticket_id)
        elif cmd == "set_queue":
            reward, err = self._set_field("queue", action, VALID_QUEUES)
            screen = self._current_screen(action.ticket_id)
        elif cmd == "set_owner":
            reward, err = self._set_owner(action)
            screen = self._current_screen(action.ticket_id)
        elif cmd == "link_duplicate":
            reward, err = self._link_duplicate(action)
            screen = self._current_screen(action.other_ticket_id or action.ticket_id)
        elif cmd == "flag_sla_breach":
            reward, err = self._flag_sla(action)
            screen = self._current_screen(action.ticket_id)
        elif cmd == "finish_episode":
            return self._finish_episode()
        else:
            err = f"Unknown command: {action.command}"
            reward = -0.05
            hint = "See mission text for allowed commands."
            screen = self._render_list()

        done = False
        if self._state.step_count >= self._max_steps:
            done = True
            return self._finish_episode(forced=True)

        summary = self._progress_line()
        return SupportDeskObservation(
            screen=screen,
            mission=self._task.mission if self._task else "",
            task_id=self._task_id,
            difficulty=self._task.difficulty if self._task else "easy",
            last_error=err,
            hint=hint,
            progress_summary=summary,
            done=done,
            reward=reward + self._shaping_bonus(),
            metadata={"step": self._state.step_count},
        )

    @property
    def state(self) -> State:
        data = self._state.model_dump()
        data["task_id"] = self._task_id
        data["finished"] = self._finished
        return State.model_validate(data)

    def _shaping_bonus(self) -> float:
        if not self._task:
            return 0.0
        total = 0.0
        w = self._workspace["tickets"]
        tid = self._task.task_id

        if tid == "task_easy_priority":
            t1 = w.get("T1", {})
            if t1.get("priority") == "high" and self._shaping_credit.get("p") is None:
                self._shaping_credit["p"] = 1.0
                total += 0.08
            if t1.get("category") == "billing" and self._shaping_credit.get("c") is None:
                self._shaping_credit["c"] = 1.0
                total += 0.08

        elif tid == "task_medium_route":
            want = {"T1": "billing_queue", "T2": "tech_queue", "T3": "billing_queue"}
            for k, q in want.items():
                key = f"q_{k}"
                if w.get(k, {}).get("queue") == q and self._shaping_credit.get(key) is None:
                    self._shaping_credit[key] = 1.0
                    total += 0.05

        elif tid == "task_hard_sla":
            if (
                w.get("T4", {}).get("duplicate_of") == "T1"
                and self._shaping_credit.get("dup") is None
            ):
                self._shaping_credit["dup"] = 1.0
                total += 0.06
            if (
                w.get("T2", {}).get("priority") == "critical"
                and self._shaping_credit.get("pri") is None
            ):
                self._shaping_credit["pri"] = 1.0
                total += 0.06
            if w.get("T1", {}).get("sla_breach") and self._shaping_credit.get("sla") is None:
                self._shaping_credit["sla"] = 1.0
                total += 0.06
            if (
                str(w.get("T1", {}).get("owner", "")).lower() == "alice"
                and self._shaping_credit.get("own") is None
            ):
                self._shaping_credit["own"] = 1.0
                total += 0.06

        return total

    def _progress_line(self) -> str:
        score, parts = grade_task(self._task_id, self._workspace)
        filled = sum(1 for v in parts.values() if v >= 1.0)
        return f"Grader preview: {filled}/{len(parts)} constraints satisfied (mean {score:.2f})."

    def _finish_episode(self, forced: bool = False) -> SupportDeskObservation:
        self._finished = True
        total, parts = grade_task(self._task_id, self._workspace)
        suffix = "\n[episode complete — step limit]" if forced else "\n[submitted]"
        return SupportDeskObservation(
            screen=self._render_list() + suffix,
            mission=self._task.mission if self._task else "",
            task_id=self._task_id,
            difficulty=self._task.difficulty if self._task else "easy",
            progress_summary=f"Final mean constraint score: {total:.3f}",
            grader_score=total,
            done=True,
            reward=float(total),
            metadata={
                "grader_breakdown": parts,
                "forced": forced,
                "final_grader_mean": total,
            },
        )

    def _obs_terminal(self, msg: str) -> SupportDeskObservation:
        return SupportDeskObservation(
            screen=msg,
            mission="",
            task_id=self._task_id,
            difficulty="easy",
            done=True,
            reward=0.0,
            metadata={"terminal": True},
        )

    def _render_list(self) -> str:
        lines: List[str] = ["=== Support queue ==="]
        for tid in sorted(self._workspace["tickets"].keys()):
            t = self._workspace["tickets"][tid]
            lines.append(
                f"- {tid}: {t['subject'][:50]} | "
                f"p={t['priority']} cat={t['category']} q={t['queue']} "
                f"owner={t['owner']} sla={t['sla_breach']} dup={t['duplicate_of']}"
            )
        return "\n".join(lines)

    def _render_detail(self, tid: str) -> str:
        if tid not in self._workspace["tickets"]:
            return self._render_list()
        t = self._workspace["tickets"][tid]
        self._workspace["opened_id"] = tid
        return (
            f"=== Ticket {tid} ===\n"
            f"Subject: {t['subject']}\n"
            f"Age (h): {t['created_hours_ago']}\n"
            f"Body:\n{t['body']}\n"
            f"---\n"
            f"priority={t['priority']} category={t['category']} queue={t['queue']}\n"
            f"owner={t['owner']} sla_breach={t['sla_breach']} duplicate_of={t['duplicate_of']}"
        )

    def _current_screen(self, ticket_id: Optional[str]) -> str:
        tid = _tid(ticket_id) or self._workspace.get("opened_id")
        if tid and tid in self._workspace["tickets"]:
            return self._render_detail(tid)
        return self._render_list()

    def _open_ticket(self, tid: Optional[str]) -> tuple[float, Optional[str]]:
        if not tid or tid not in self._workspace["tickets"]:
            return -0.05, "Invalid or missing ticket_id."
        self._workspace["opened_id"] = tid
        return 0.03, None

    def _set_field(
        self,
        field: str,
        action: SupportDeskAction,
        allowed: set[str],
    ) -> tuple[float, Optional[str]]:
        tid = _tid(action.ticket_id)
        val = _norm(action.value)
        if not tid or tid not in self._workspace["tickets"]:
            return -0.05, "Invalid or missing ticket_id."
        if val not in allowed:
            return (
                -0.05,
                f"Invalid {field} {action.value!r}. Allowed: {sorted(allowed)}",
            )
        self._workspace["tickets"][tid][field] = val
        return 0.04, None

    def _set_owner(self, action: SupportDeskAction) -> tuple[float, Optional[str]]:
        tid = _tid(action.ticket_id)
        val = (action.value or "").strip()
        if not tid or tid not in self._workspace["tickets"]:
            return -0.05, "Invalid or missing ticket_id."
        if not val:
            return -0.05, "owner value required."
        self._workspace["tickets"][tid]["owner"] = val
        return 0.04, None

    def _link_duplicate(self, action: SupportDeskAction) -> tuple[float, Optional[str]]:
        primary = _tid(action.ticket_id)
        dup = _tid(action.other_ticket_id)
        if not primary or not dup:
            return -0.05, "link_duplicate needs ticket_id (primary) and other_ticket_id (duplicate)."
        if primary not in self._workspace["tickets"] or dup not in self._workspace["tickets"]:
            return -0.05, "Unknown ticket id."
        self._workspace["tickets"][dup]["duplicate_of"] = primary
        return 0.05, None

    def _flag_sla(self, action: SupportDeskAction) -> tuple[float, Optional[str]]:
        tid = _tid(action.ticket_id)
        if not tid or tid not in self._workspace["tickets"]:
            return -0.05, "Invalid or missing ticket_id."
        self._workspace["tickets"][tid]["sla_breach"] = True
        return 0.03, None


def _tid(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    s = raw.strip()
    if len(s) >= 2 and s[0] in "Tt" and s[1:].isdigit():
        return "T" + s[1:]
    return s.upper() if s.startswith("t") else s


def _norm(s: Optional[str]) -> str:
    return (s or "").strip().lower()

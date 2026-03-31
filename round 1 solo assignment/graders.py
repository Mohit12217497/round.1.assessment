from __future__ import annotations

from typing import Any, Dict, Tuple

from .tasks import get_task


def _norm(s: str | None) -> str:
    return (s or "").strip().lower()


def grade_task(task_id: str, workspace: Dict[str, Any]) -> Tuple[float, Dict[str, float]]:
    tickets: Dict[str, Dict[str, Any]] = workspace["tickets"]
    get_task(task_id)

    if task_id == "task_easy_priority":
        t1 = tickets.get("T1", {})
        p_ok = 1.0 if _norm(t1.get("priority")) == "high" else 0.0
        c_ok = 1.0 if _norm(t1.get("category")) == "billing" else 0.0
        parts = {"priority_high": p_ok, "category_billing": c_ok}
        return sum(parts.values()) / len(parts), parts

    if task_id == "task_medium_route":
        want = {"T1": "billing_queue", "T2": "tech_queue", "T3": "billing_queue"}
        parts = {}
        for tid, q in want.items():
            got = _norm(tickets.get(tid, {}).get("queue"))
            parts[f"queue_{tid}"] = 1.0 if got == q else 0.0
        return sum(parts.values()) / len(parts), parts

    if task_id == "task_hard_sla":
        t1 = tickets.get("T1", {})
        t2 = tickets.get("T2", {})
        t4 = tickets.get("T4", {})
        dup_ok = 1.0 if _norm(t4.get("duplicate_of")) == "t1" else 0.0
        pri_ok = 1.0 if _norm(t2.get("priority")) == "critical" else 0.0
        sla_ok = 1.0 if bool(t1.get("sla_breach")) else 0.0
        own_ok = 1.0 if _norm(t1.get("owner")) == "alice" else 0.0
        parts = {
            "duplicate_T4_to_T1": dup_ok,
            "T2_critical": pri_ok,
            "T1_sla_flag": sla_ok,
            "T1_owner_alice": own_ok,
        }
        return sum(parts.values()) / len(parts), parts

    raise ValueError(f"No grader for {task_id}")

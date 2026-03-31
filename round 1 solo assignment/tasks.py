from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class TicketSpec:
    ticket_id: str
    subject: str
    body: str
    created_hours_ago: float


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    difficulty: str
    mission: str
    tickets: List[TicketSpec]


TASK_SPECS: Dict[str, TaskSpec] = {
    "task_easy_priority": TaskSpec(
        task_id="task_easy_priority",
        difficulty="easy",
        mission=(
            "Ticket T1 is about a double billing charge. "
            "Set priority to high and category to billing, then finish_episode."
        ),
        tickets=[
            TicketSpec(
                ticket_id="T1",
                subject="Double charge on subscription",
                body="I was charged twice for subscription #4521 this month.",
                created_hours_ago=4.0,
            ),
        ],
    ),
    "task_medium_route": TaskSpec(
        task_id="task_medium_route",
        difficulty="medium",
        mission=(
            "T1 and T3 go to billing_queue, T2 goes to tech_queue. "
            "Then finish_episode."
        ),
        tickets=[
            TicketSpec(
                ticket_id="T1",
                subject="Invoice mismatch",
                body="My invoice does not match the advertised price.",
                created_hours_ago=2.0,
            ),
            TicketSpec(
                ticket_id="T2",
                subject="VPN drops every hour",
                body="Corporate VPN disconnects hourly; need stable tunnel.",
                created_hours_ago=6.0,
            ),
            TicketSpec(
                ticket_id="T3",
                subject="Refund status",
                body="Please confirm refund for order #9912 to my card.",
                created_hours_ago=1.0,
            ),
        ],
    ),
    "task_hard_sla": TaskSpec(
        task_id="task_hard_sla",
        difficulty="hard",
        mission=(
            "Link T4 as duplicate of T1. Set T2 to critical. "
            "Flag SLA breach on T1. Set T1 owner to alice. Then finish_episode."
        ),
        tickets=[
            TicketSpec(
                ticket_id="T1",
                subject="API latency regression",
                body="Checkout API p99 > 2s since yesterday.",
                created_hours_ago=30.0,
            ),
            TicketSpec(
                ticket_id="T2",
                subject="Payments API returning 500s",
                body="Production payment service failing; customers cannot pay.",
                created_hours_ago=0.5,
            ),
            TicketSpec(
                ticket_id="T3",
                subject="Password reset email delay",
                body="Reset emails arrive 20 minutes late.",
                created_hours_ago=3.0,
            ),
            TicketSpec(
                ticket_id="T4",
                subject="Duplicate: API latency regression",
                body="Same latency issue as T1 — duplicate report.",
                created_hours_ago=28.0,
            ),
        ],
    ),
}


def list_task_ids() -> List[str]:
    return list(TASK_SPECS.keys())


def get_task(task_id: str) -> TaskSpec:
    if task_id not in TASK_SPECS:
        raise ValueError(f"Unknown task_id: {task_id}")
    return TASK_SPECS[task_id]


def initial_workspace(spec: TaskSpec) -> Dict[str, Any]:
    tickets: Dict[str, Dict[str, Any]] = {}
    for t in spec.tickets:
        tickets[t.ticket_id] = {
            "subject": t.subject,
            "body": t.body,
            "created_hours_ago": t.created_hours_ago,
            "priority": "medium",
            "category": "general",
            "queue": "general_queue",
            "owner": "unassigned",
            "duplicate_of": None,
            "sla_breach": False,
        }
    return {
        "tickets": tickets,
        "opened_id": None,
    }

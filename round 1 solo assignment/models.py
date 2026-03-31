from __future__ import annotations

from typing import Optional

from openenv.core.env_server.types import Action, Observation
from pydantic import Field


class SupportDeskAction(Action):
    command: str = Field(
        ...,
        description="Command name",
    )
    ticket_id: Optional[str] = Field(default=None, description="Ticket id")
    value: Optional[str] = Field(default=None, description="Value for set_* actions")
    other_ticket_id: Optional[str] = Field(default=None, description="Second ticket for duplicates")


class SupportDeskObservation(Observation):
    screen: str = Field(default="", description="Console text")
    mission: str = Field(default="", description="Goal")
    task_id: str = Field(default="", description="Task id")
    difficulty: str = Field(default="easy", description="easy|medium|hard")
    last_error: Optional[str] = Field(default=None, description="Last error")
    hint: Optional[str] = Field(default=None, description="Hint")
    progress_summary: str = Field(default="", description="Progress")
    grader_score: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Final score",
    )

from __future__ import annotations

from typing import Any, Dict

from openenv.core import EnvClient
from openenv.core.client_types import StepResult
from openenv.core.env_server.types import State

from .models import SupportDeskAction, SupportDeskObservation


class SupportDeskEnv(EnvClient[SupportDeskAction, SupportDeskObservation, State]):
    def _step_payload(self, action: SupportDeskAction) -> Dict[str, Any]:
        return action.model_dump()

    def _parse_result(self, payload: Dict[str, Any]) -> StepResult[SupportDeskObservation]:
        obs_raw = dict(payload.get("observation") or {})
        obs_raw["reward"] = payload.get("reward")
        obs_raw["done"] = payload.get("done", False)
        if "metadata" not in obs_raw:
            obs_raw["metadata"] = {}
        observation = SupportDeskObservation.model_validate(obs_raw)
        return StepResult(
            observation=observation,
            reward=payload.get("reward"),
            done=payload.get("done", False),
        )

    def _parse_state(self, payload: Dict[str, Any]) -> State:
        return State.model_validate(payload)

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

from openai import OpenAI

from support_desk_env.models import SupportDeskAction
from support_desk_env.server.support_desk_environment import SupportDeskEnvironment
from support_desk_env.tasks import list_task_ids


API_BASE_URL = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
API_KEY = os.getenv("HF_TOKEN") or os.getenv("OPENAI_API_KEY") or ""
MODEL_NAME = os.getenv("MODEL_NAME", "meta-llama/Llama-3.3-70B-Instruct")
MAX_STEPS = 24
TEMPERATURE = 0.0

SYSTEM_PROMPT = """You control a simulated IT support ticketing console.
Reply with a single JSON object only (no markdown), matching this schema:
{
  "command": "<list_tickets|open_ticket|set_priority|set_category|set_queue|link_duplicate|set_owner|flag_sla_breach|finish_episode|noop>",
  "ticket_id": "<string or null>",
  "value": "<string or null>",
  "other_ticket_id": "<string or null>"
}
Use lowercase for priorities (low, medium, high, critical), categories (billing, technical, general),
queues (billing_queue, tech_queue, general_queue). For link_duplicate, ticket_id is the primary ticket,
other_ticket_id is the duplicate."""


def _oracle_actions(task_id: str) -> List[SupportDeskAction]:
    if task_id == "task_easy_priority":
        return [
            SupportDeskAction(command="set_priority", ticket_id="T1", value="high"),
            SupportDeskAction(command="set_category", ticket_id="T1", value="billing"),
            SupportDeskAction(command="finish_episode"),
        ]
    if task_id == "task_medium_route":
        return [
            SupportDeskAction(command="set_queue", ticket_id="T1", value="billing_queue"),
            SupportDeskAction(command="set_queue", ticket_id="T2", value="tech_queue"),
            SupportDeskAction(command="set_queue", ticket_id="T3", value="billing_queue"),
            SupportDeskAction(command="finish_episode"),
        ]
    if task_id == "task_hard_sla":
        return [
            SupportDeskAction(command="link_duplicate", ticket_id="T1", other_ticket_id="T4"),
            SupportDeskAction(command="set_priority", ticket_id="T2", value="critical"),
            SupportDeskAction(command="flag_sla_breach", ticket_id="T1"),
            SupportDeskAction(command="set_owner", ticket_id="T1", value="alice"),
            SupportDeskAction(command="finish_episode"),
        ]
    raise ValueError(task_id)


_JSON_RE = re.compile(r"\{[^{}]*\}", re.DOTALL)


def _parse_llm_json(text: str) -> Dict[str, Any]:
    raw = text.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    m = _JSON_RE.search(raw)
    if m:
        return json.loads(m.group(0))
    raise ValueError("No JSON in model output")


def _llm_action(client: OpenAI, user_text: str) -> SupportDeskAction:
    resp = client.chat.completions.create(
        model=MODEL_NAME,
        temperature=TEMPERATURE,
        max_tokens=200,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ],
    )
    content = (resp.choices[0].message.content or "").strip()
    data = _parse_llm_json(content)
    return SupportDeskAction(
        command=str(data.get("command", "noop")),
        ticket_id=data.get("ticket_id"),
        value=data.get("value"),
        other_ticket_id=data.get("other_ticket_id"),
    )


def run_episode(
    env: SupportDeskEnvironment,
    task_id: str,
    client: Optional[OpenAI],
    seed: int = 42,
) -> float:
    obs = env.reset(seed=seed, task_id=task_id, max_steps=MAX_STEPS)
    if client is None:
        for action in _oracle_actions(task_id):
            obs = env.step(action)
            if obs.done:
                break
    else:
        steps = 0
        while not obs.done and steps < MAX_STEPS:
            user_text = (
                f"Task: {obs.mission}\n"
                f"Screen:\n{obs.screen}\n"
                f"Progress: {obs.progress_summary}\n"
                f"Error: {obs.last_error}\n"
                "Choose the next JSON action."
            )
            action = _llm_action(client, user_text)
            obs = env.step(action)
            steps += 1

    score = obs.grader_score
    if score is None:
        score = float(obs.reward or 0.0)
    return float(score)


def main() -> None:
    client: Optional[OpenAI] = None
    if API_KEY:
        client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)
    else:
        print("No API key set, using built-in oracle.")

    env = SupportDeskEnvironment()
    results: Dict[str, float] = {}
    for tid in list_task_ids():
        s = run_episode(env, tid, client, seed=42)
        results[tid] = s
        print(f"{tid}: {s:.4f}")

    mean = sum(results.values()) / max(len(results), 1)
    print(f"mean_score: {mean:.4f}")
    out_path = os.path.join(os.path.dirname(__file__), "baseline_scores.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"scores": results, "mean": mean}, f, indent=2)


if __name__ == "__main__":
    main()

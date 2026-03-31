from support_desk_env.graders import grade_task
from support_desk_env.models import SupportDeskAction
from support_desk_env.server.support_desk_environment import SupportDeskEnvironment
from support_desk_env.tasks import TASK_SPECS, get_task, initial_workspace, list_task_ids


def test_grader_scores_in_unit_interval():
    for tid in list_task_ids():
        ws = initial_workspace(get_task(tid))
        s, parts = grade_task(tid, ws)
        assert 0.0 <= s <= 1.0
        for v in parts.values():
            assert 0.0 <= v <= 1.0


def test_easy_perfect_score():
    spec = TASK_SPECS["task_easy_priority"]
    ws = initial_workspace(spec)
    ws["tickets"]["T1"]["priority"] = "high"
    ws["tickets"]["T1"]["category"] = "billing"
    s, _ = grade_task("task_easy_priority", ws)
    assert abs(s - 1.0) < 1e-9


def test_oracle_episode_easy():
    env = SupportDeskEnvironment()
    env.reset(seed=42, task_id="task_easy_priority")
    for cmd, tid, val, other in [
        ("set_priority", "T1", "high", None),
        ("set_category", "T1", "billing", None),
        ("finish_episode", None, None, None),
    ]:
        a = SupportDeskAction(command=cmd, ticket_id=tid, value=val, other_ticket_id=other)
        obs = env.step(a)
    assert obs.done
    assert obs.grader_score is not None
    assert obs.grader_score >= 0.99

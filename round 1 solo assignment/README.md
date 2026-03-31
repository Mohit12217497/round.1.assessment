# support desk env (OpenEnv)

Fake IT support queue in text form: you set priority, category, queues, link dupes, SLA flag, owner. Three tasks with graders 0–1.

## run

```bash
pip install -e ".[dev]"
python -m uvicorn support_desk_env.server.app:app --host 127.0.0.1 --port 8011
```

Root URL `/` returns 404 — that's normal. Use `/docs` or `/health`.

Stateful runs go over WebSocket (`SupportDeskEnv` client), not plain POST /step without a session.

## inference

Needs `API_BASE_URL`, `MODEL_NAME`, `HF_TOKEN` (or `OPENAI_API_KEY`) for the LLM. If those aren't set, `inference.py` runs a fixed oracle and still prints scores.

```bash
python inference.py
```

## validate

```bash
openenv validate
openenv validate --url http://127.0.0.1:8011
```

## docker

```bash
docker build -t support-desk .
docker run -p 8000:8000 support-desk
```

HF Space: docker SDK, repo on a short path (no spaces in folder name). Container uses `$PORT` if set.

## tasks

- `task_easy_priority` — one ticket, priority + category  
- `task_medium_route` — three tickets, queues  
- `task_hard_sla` — duplicate link, critical, SLA, owner  

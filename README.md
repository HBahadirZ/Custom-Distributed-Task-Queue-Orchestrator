# Custom Distributed Task Queue & Orchestrator

[![CI](https://github.com/USERNAME/distributed-task-queue/actions/workflows/ci.yml/badge.svg)](https://github.com/USERNAME/distributed-task-queue/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A lightweight, production-style **distributed task queue** built from scratch with **FastAPI**, **Redis**, and **multiprocessing workers** — inspired by Celery and RQ. Submit heavy work over HTTP, return immediately with a task ID, and let isolated worker processes execute Pillow, ReportLab, and pandas jobs in parallel.

---

## What you get

| Capability | Demo output |
|------------|-------------|
| **Async task submission** | Non-blocking `202 Accepted` + poll by `task_id` |
| **Image optimization** | [Before / after resize](#results-image-optimization) |
| **PDF report generation** | [Report preview + sample PDF](#results-pdf-report) |
| **Data aggregation** | [Summary chart + JSON](#results-data-crunch) |
| **Fault isolation** | [Failure with traceback](#fault-tolerance) |
| **Horizontal scale** | `docker compose up --scale worker=N` |

---

## Architecture

```mermaid
flowchart LR
  Client[ClientApp] -->|POST_submit| API[FastAPI_Orchestrator]
  API -->|LPUSH_task| RedisQueue[Redis_List_queue]
  API -->|HSET_PENDING| RedisState[Redis_Hash_backend]
  WorkerPool[WorkerPool_Master] -->|BRPOP| RedisQueue
  WorkerPool -->|HSET_STARTED_SUCCESS_FAILURE| RedisState
  Client -->|GET_status| API
  API -->|HGET| RedisState
```

| Component | Role |
|-----------|------|
| **Orchestrator** | FastAPI gateway — enqueues tasks, tracks status |
| **Redis list** | FIFO queue via `LPUSH` / `BRPOP` (blocking, no polling) |
| **Redis hashes** | Per-task lifecycle: `PENDING` → `STARTED` → `SUCCESS` / `FAILURE` |
| **Master + workers** | `multiprocessing` pool bypasses the GIL for CPU-bound work |

### Task lifecycle

```mermaid
stateDiagram-v2
  [*] --> PENDING: POST /tasks/submit
  PENDING --> STARTED: worker BRPOP
  STARTED --> SUCCESS: task completes
  STARTED --> FAILURE: exception captured
  SUCCESS --> [*]
  FAILURE --> [*]
```

### Horizontal scaling

```mermaid
flowchart TB
  subgraph redis [Redis]
    Q[task_queue list]
    H[task state hashes]
  end
  API[orchestrator] --> Q
  API --> H
  W1[worker container 1] --> Q
  W2[worker container 2] --> Q
  W3[worker container N] --> Q
  W1 --> H
  W2 --> H
  W3 --> H
```

---

## API shape

**Submit** — returns immediately:

```json
{
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "PENDING"
}
```

**Poll** — until `SUCCESS` or `FAILURE`:

```json
{
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "SUCCESS",
  "result": {
    "original_bytes": 245000,
    "output_bytes": 89000,
    "bytes_saved": 156000
  }
}
```

Full captured examples: [`docs/assets/api-responses.json`](docs/assets/api-responses.json)

![OpenAPI docs](docs/assets/openapi-screenshot.png)

Interactive docs when running: **http://localhost:8080/docs**

---

## Results: Image optimization

Pillow resizes the longest side while preserving aspect ratio. Workers run in separate OS processes (true parallelism).

| Before | After |
|--------|-------|
| ![Original](docs/assets/resize-before.png) | ![Resized](docs/assets/resize-after.png) |

![Before and after comparison](docs/assets/resize-before-after.png)

Task path: `queue_engine.tasks.resize_image`

---

## Results: PDF report

ReportLab builds a multi-section PDF from CSV statistics.

![Report first page](docs/assets/report-preview.png)

Download: [`docs/assets/sample-report.pdf`](docs/assets/sample-report.pdf)

Task path: `queue_engine.tasks.generate_pdf_report`

---

## Results: Data crunch

Pandas aggregates numeric columns and writes structured JSON.

![Summary chart](docs/assets/crunch-summary-chart.png)

Example summary ([`docs/assets/crunch-summary.json`](docs/assets/crunch-summary.json)):

| Column | Mean | Max |
|--------|------|-----|
| revenue | 117,100 | 150,200 |
| units_sold | 415.6 | 530 |
| support_tickets | 14.4 | 22 |

Task path: `queue_engine.tasks.crunch_dataset`

---

## Fault tolerance

Failed tasks never crash the worker loop. Tracebacks are stored in Redis:

```json
{
  "status": "FAILURE",
  "error": "Intentional failure for demo",
  "traceback": "Traceback (most recent call last):\n  ...\nRuntimeError: ..."
}
```

See [`docs/assets/failure-response.json`](docs/assets/failure-response.json). Demo task: `queue_engine.tasks.fail_on_purpose`.

---

## Features (Python fundamentals)

- **GIL bypass** — CPU-bound work in `multiprocessing` child processes
- **Dynamic dispatch** — `importlib` + `getattr` load `module.function` by name
- **Graceful shutdown** — `SIGTERM` / `SIGINT` drain in-flight tasks before exit
- **Defensive execution** — exceptions caught, serialized, worker continues
- **Security whitelist** — only `queue_engine.tasks.*` paths accepted (documented tradeoff)

---

## Quickstart (Docker)

<details>
<summary><strong>Run the full stack</strong></summary>

```bash
docker compose up --build
```

API: **http://localhost:8080** (mapped from container port 8000).

In another terminal:

```bash
# Health check
curl http://localhost:8080/health

# Submit image resize
curl -X POST http://localhost:8080/tasks/submit \
  -H "Content-Type: application/json" \
  -d '{
    "task_path": "queue_engine.tasks.resize_image",
    "kwargs": {
      "input_path": "/workspace/data/samples/photo.png",
      "output_path": "/workspace/data/out/photo_resized.jpg",
      "max_side": 800
    }
  }'

# Poll status (replace TASK_ID)
curl http://localhost:8080/tasks/TASK_ID

# Run all example tasks
docker compose exec orchestrator python -m client.submit_examples
```

Scale workers:

```bash
docker compose up --build --scale worker=3
```

</details>

---

## Project structure

```
.github/workflows/ci.yml
src/
  orchestrator/     # FastAPI API
  queue_engine/     # broker, master, worker, tasks
  client/           # example submit script
scripts/
  create_samples.py
  generate_demo_assets.py
tests/
docs/assets/        # README visuals (committed)
data/samples/       # input files
docker-compose.yml
Dockerfile
pyproject.toml
```

---

## Development

```bash
pip install -e ".[dev]"
python scripts/create_samples.py
pytest -v
python scripts/generate_demo_assets.py   # refresh docs/assets
ruff check src tests scripts
```

---

## Comparison with Celery / RQ

| Feature | This project | Celery / RQ |
|---------|--------------|-------------|
| Redis FIFO queue | Yes | Yes |
| HTTP submit API | Yes | Via extra services |
| Multiprocessing workers | Yes | Optional / varies |
| Retries, cron, chords | No | Yes |
| Auth / multi-tenant | No | Plugins |

---

## License

MIT — see [LICENSE](LICENSE).

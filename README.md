# JobForge

A distributed background job queue built with **Python, FastAPI, Redis, and PostgreSQL**. Clients submit jobs through a REST API, and a pool of concurrent workers executes them, retrying failures with exponential backoff.

![Two workers splitting jobs between them](docs/two-workers.png)

*Six jobs submitted at once are split between two workers (3 each). No job is ever picked up by both.*

## Features

- **REST API** to submit jobs and check their status
- **Concurrent workers**: run as many as you like; each job is delivered to exactly one worker
- **Automatic retries with exponential backoff** (2s, 4s, 8s, ...) up to a configurable maximum number of attempts
- **Durable job state** in PostgreSQL: status, attempts, result, and error for every job
- **Pluggable tasks**: add a new job type by writing one function and registering it
- **Test suite** (pytest) covering the API and the retry logic

## Architecture

```mermaid
flowchart LR
    Client -->|POST /jobs| API[FastAPI API]
    API -->|1. save job| PG[(PostgreSQL)]
    API -->|2. push job id| Q[(Redis queue)]
    Q -->|BRPOP| W1[Worker 1]
    Q -->|BRPOP| W2[Worker 2]
    W1 -->|status, result, error| PG
    W2 -->|status, result, error| PG
    W1 -->|failed? schedule retry| S[(Redis sorted set)]
    S -->|promote when due| Q
```

### Job lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running: worker picks it up
    running --> succeeded: task returns
    running --> retrying: task raises, attempts left
    retrying --> running: backoff elapsed
    running --> failed: task raises, no attempts left
```

## How it works

- **Submitting:** the API saves the job to PostgreSQL *first*, then pushes its id onto a Redis list. This order means a fast worker can never look for a job that is not in the database yet.
- **Claiming jobs without conflicts:** workers use Redis `BRPOP`, which removes an item atomically. If several workers are waiting, each job goes to exactly one of them, with no locks needed.
- **Retrying:** when a task fails and attempts remain, the job is marked `retrying` and added to a Redis sorted set scored by the time it should run again (`2^attempts` seconds from now). Every worker periodically promotes due jobs back onto the main queue. `ZREM` returns 1 only for the single worker that removed the entry, so a job is never promoted twice.
- **Source of truth:** PostgreSQL holds all job state. Redis only holds job ids.

## Tech stack

| Layer | Tools |
|---|---|
| API | Python 3.11, FastAPI, Pydantic |
| Queue | Redis |
| Database | PostgreSQL, SQLAlchemy |
| Infrastructure | Docker, Docker Compose |
| Testing | pytest, httpx |

## API

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/jobs` | Submit a job. Returns `201` with the job (`status: pending`) |
| `GET` | `/jobs/{job_id}` | Get a job's status, attempts, result, and error |
| `GET` | `/health` | Health check |

Example request body for `POST /jobs`:

```json
{"task_type": "send_email", "payload": {"to": "test@example.com"}}
```

Interactive docs are served at `http://127.0.0.1:8000/docs`.

Included task types: `send_email` (simulates 2 seconds of slow work) and `always_fails` (always raises an error, for demonstrating retries).

## Getting started

**Prerequisites:** Python 3.11+, Docker Desktop, Git

```bash
# 1. Clone and enter the project
git clone https://github.com/saranya-445/jobforge.git
cd jobforge

# 2. Create a virtual environment and install dependencies
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Start PostgreSQL and Redis
docker compose up -d db redis

# 4. Start the API
uvicorn app.main:app --reload
```

In one or more **other terminals** (with the virtual environment activated), start workers:

```bash
python -m app.worker
```

Then open `http://127.0.0.1:8000/docs`, submit a job with `POST /jobs`, and fetch it with `GET /jobs/{job_id}`. Start a second worker and submit several jobs at once to watch them split the work.

## Running the tests

With the PostgreSQL container running (importing the app creates the table):

```bash
python -m pytest -v
```

The tests use a throwaway in-memory database and do not touch your real data or Redis queue.

## Project structure

```
jobforge/
├── app/
│   ├── main.py          # FastAPI routes
│   ├── models.py        # Job table definition
│   ├── schemas.py       # Request/response models
│   ├── database.py      # Database connection
│   ├── redis_queue.py   # Queue, scheduling, and promotion logic
│   ├── tasks.py         # Task functions and registry
│   └── worker.py        # Worker loop and retry handling
├── tests/
│   ├── conftest.py
│   ├── test_api.py
│   └── test_worker.py
├── docs/
│   └── two-workers.png
└── docker-compose.yml
```

## Known limitations and roadmap

- [ ] Run the API and workers in Docker Compose (currently only PostgreSQL and Redis are containerized)
- [ ] CI with GitHub Actions to run the tests on every push
- [ ] Recover jobs stuck in `running` when a worker crashes mid-job (for example, with a visibility timeout)
- [ ] Priority scheduling (jobs store a `priority`, but it is not used for ordering yet)
- [ ] Monitoring dashboard (queue depth, failures, throughput)
- [ ] Benchmarks with different numbers of workers

# Dockerizing the Writing Evaluation Backend

This guide walks you through containerizing the FastAPI backend located in
[`backend/`](backend/). After following these steps you will have a reproducible
image that runs the API on port `8000`, persists the SQLite database across
restarts via a Docker volume, and reads configuration from environment
variables.

---

## Prerequisites

- Docker Desktop (macOS/Windows) or Docker Engine 24+ (Linux) installed and running.
  Verify with:
  ```bash
  docker --version
  docker compose version
  ```
- Ollama installed and running with local Qwen models (used by the
  `/submissions` evaluation flow).
- A long random `JWT_SECRET` (any 32+ byte hex/base64 string).
- Working directory for all commands below: the **repo root**
  (`/Users/nayhtet/code/ai_portforlio_projects/IELTS_v2`).

---

## Step 1 — Create `backend/.dockerignore`

This keeps the build context small and prevents local artifacts (virtualenv,
secrets, SQLite file) from leaking into the image.

Create a new file at `backend/.dockerignore` with the following contents:

```gitignore
# Virtual envs / caches
.venv/
venv/
__pycache__/
*.pyc
*.pyo
.pytest_cache/
.mypy_cache/
.ruff_cache/

# Local runtime data
*.db
*.db-journal
*.sqlite
*.sqlite3

# Secrets & local config
.env
.env.*
!.env.example

# Dev / test artifacts
tests/
.coverage
coverage.xml
htmlcov/

# Editor / OS
.idea/
.vscode/
.DS_Store

# VCS
.git/
.gitignore
```

> Note: excluding `tests/` keeps the runtime image lean. Run tests on the host
> (or in a separate dev stage) instead.

---

## Step 2 — Create `backend/Dockerfile`

A single-stage, slim, production-style image. It runs as a non-root user and
writes the SQLite file to `/app/data`, which we will mount as a volume.

Create a new file at `backend/Dockerfile` with the following contents:

```dockerfile
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY app /app/app

RUN groupadd --system app \
    && useradd --system --gid app --home /app app \
    && mkdir -p /app/data \
    && chown -R app:app /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Key points:

- Schema creation and prompt seeding happen automatically in
  [`backend/app/main.py`](backend/app/main.py) inside the `lifespan` handler,
  so no separate migration command is needed.
- `bcrypt==4.0.1` ships prebuilt wheels for `linux/amd64` and `linux/arm64`, so
  no compiler toolchain is required in the image.
- The container listens on `0.0.0.0:8000`; map it to any host port you like.

---

## Step 3 — Build the image

From the repo root:

```bash
docker build -t ielts-backend:latest ./backend
```

Check the image exists:

```bash
docker images ielts-backend
```

---

## Step 4 — Prepare environment variables

The SQLite file must live on a persistent volume, so override `DATABASE_URL`
to point inside `/app/data`. The four leading slashes after `sqlite+aiosqlite:`
are intentional — they produce an **absolute** path (`/app/data/ielts.db`).

Create `backend/.env` (do not commit it) based on
[`backend/.env.example`](backend/.env.example):

```dotenv
DATABASE_URL=sqlite+aiosqlite:////app/data/ielts.db
JWT_SECRET=replace-with-a-long-random-string
JWT_ALGORITHM=HS256
JWT_EXPIRES_MINUTES=1440
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_MODEL=qwen2.5:latest
LOG_LEVEL=INFO
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

If your web app runs on a different origin, add it to `CORS_ORIGINS`
(comma-separated).

---

## Step 5 — Run the container

Create a named volume once, then start the container:

```bash
docker volume create ielts_data

docker run -d \
  --name ielts-backend \
  --env-file backend/.env \
  -p 8000:8000 \
  -v ielts_data:/app/data \
  --restart unless-stopped \
  ielts-backend:latest
```

Flags recap:

- `--env-file backend/.env` — injects all config values.
- `-v ielts_data:/app/data` — persists `ielts.db` across container restarts
  and image rebuilds.
- `-p 8000:8000` — exposes the API on `http://localhost:8000`.
- `--restart unless-stopped` — auto-restart on crash and on Docker daemon
  restart.

---

## Step 6 — Verify it's running

```bash
curl http://localhost:8000/health
# {"status":"ok"}

docker logs -f ielts-backend
# Expect JSON lines including "Application startup complete."
```

Try a register + login round-trip:

```bash
curl -X POST http://localhost:8000/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"test@example.com","password":"hunter22hunter","display_name":"Tester"}'
```

You should get back an access token and a user object.

---

## Step 7 (optional) — `docker-compose.yml`

For a single-command workflow, create `docker-compose.yml` at the **repo root**:

```yaml
services:
  backend:
    build:
      context: ./backend
    image: ielts-backend:latest
    container_name: ielts-backend
    env_file:
      - ./backend/.env
    ports:
      - "8000:8000"
    volumes:
      - ielts_data:/app/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8000/health"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s

volumes:
  ielts_data:
```

Then:

```bash
docker compose up -d --build   # build + start
docker compose logs -f backend # tail logs
docker compose down            # stop (volume preserved)
docker compose down -v         # stop + wipe the SQLite volume
```

---

## Common tasks

| Task | Command |
| --- | --- |
| Rebuild after code changes | `docker build -t ielts-backend:latest ./backend && docker restart ielts-backend` |
| Rebuild via compose | `docker compose up -d --build` |
| Tail logs | `docker logs -f ielts-backend` |
| Shell into the container | `docker exec -it ielts-backend /bin/bash` |
| Inspect the SQLite file | `docker run --rm -v ielts_data:/data alpine ls -lah /data` |
| Reset the database | `docker rm -f ielts-backend && docker volume rm ielts_data` |
| Stop and remove container | `docker rm -f ielts-backend` |

---

## Troubleshooting

- **Evaluation errors from `/submissions`** — Ollama is unreachable or model
  is missing. Confirm `OLLAMA_BASE_URL`, run `ollama pull qwen2.5:latest`,
  and restart the container.
- **Frontend blocked by CORS** — add the web app origin to `CORS_ORIGINS` in
  `backend/.env` (comma-separated) and restart. See
  [`backend/app/core/config.py`](backend/app/core/config.py) for how the list
  is parsed.
- **`sqlite3.OperationalError: unable to open database file`** — the
  `DATABASE_URL` path is not writable. Confirm you used four slashes
  (`sqlite+aiosqlite:////app/data/ielts.db`) and that the `ielts_data` volume
  is mounted at `/app/data`.
- **`permission denied` on `/app/data`** — only an issue with bind mounts on
  Linux. Either use a named volume (recommended, as shown above), or
  `chown 1000:1000` the host directory before mounting.
- **`bcrypt` errors on exotic architectures** — the pinned `bcrypt==4.0.1` has
  wheels for `linux/amd64` and `linux/arm64`. On other platforms, build with
  `docker buildx build --platform linux/amd64 ...` or add `build-essential`
  + `libffi-dev` to the apt install line in the Dockerfile.
- **Port 8000 already in use** — change the host side of the port mapping,
  e.g. `-p 8080:8000`.

---

## What's next

- Containerize the Vite frontend in [`web-app/`](web-app/) and wire both
  services together in the same `docker-compose.yml`.
- Swap SQLite for Postgres by changing `DATABASE_URL` and adding a `db`
  service to compose — the SQLAlchemy async layer already supports it.
- Publish the image to a registry (GHCR, Docker Hub) via CI for deploys.

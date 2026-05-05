# Writing Evaluation Backend (FastAPI + SQLite)

FastAPI backend for IELTS Writing practice. Supports learner auth, Task 1/Task 2
questions, essay submission + evaluation, records, and admin question CRUD.

Evaluator branding in this repository is standardized to **Ollama + Qwen**
(`qwen2.5:latest` for essay evaluation, `qwen3-vl:4b` for Task 1 image context).

## Stack

- FastAPI + Uvicorn
- SQLAlchemy 2.x async + aiosqlite
- `passlib[bcrypt]` for password hashing
- `python-jose` for JWT (HS256)
- `httpx` for Ollama HTTP calls

## Setup

```bash
cd backend
conda run -n prototyping pip install -r requirements.txt
cp .env.example .env
```

Pull required models:

```bash
ollama pull qwen2.5:latest
ollama pull qwen3-vl:4b
```

Run API:

```bash
cd backend
conda run -n prototyping uvicorn app.main:app --reload --port 8000
```

## Optional local seed users

Set in `.env` and restart API:

| Variable | Effect |
| -------- | ------ |
| `SEED_DEFAULT_SUPERADMIN=true` | Creates `superadmin@mail.com` / `password` (`superadmin`) if missing |
| `SEED_DEMO_USERS=true` | Creates `admin@mail.com` / `password` (`admin`) and `learner@mail.com` / `password` (`learner`) if missing |

Use seeded credentials only for local development.

## Environment

| Variable | Description |
| -------- | ----------- |
| `DATABASE_URL` | SQLAlchemy async URL, default `sqlite+aiosqlite:///./ielts.db` |
| `JWT_SECRET` | HMAC secret used to sign access tokens |
| `JWT_ALGORITHM` | JWT algorithm, default `HS256` |
| `JWT_EXPIRES_MINUTES` | Access token TTL in minutes, default `1440` |
| `OLLAMA_BASE_URL` | Ollama base URL, default `http://localhost:11434` |
| `OLLAMA_MODEL` | Evaluation model, default `qwen2.5:latest` |
| `OLLAMA_TIMEOUT_SECONDS` | HTTP timeout for evaluation requests |
| `LOG_LEVEL` | Root logger level, default `INFO` |
| `CORS_ORIGINS` | Comma-separated list of allowed origins |
| `SEED_DEFAULT_SUPERADMIN` | If `true`, seed `superadmin@mail.com` (local dev only) |
| `SEED_DEMO_USERS` | If `true`, seed `admin@mail.com` and `learner@mail.com` (local dev only) |
| `UPLOAD_DIR` | Task 1 image uploads directory (default `./uploads/task1`) |
| `MAX_UPLOAD_MB` | Max upload size for Task 1 images |

## API Summary

| Method | Path | Auth | Description |
| ------ | ---- | ---- | ----------- |
| POST | `/auth/register` | no | Create learner account + issue token |
| POST | `/auth/login` | no | Login + issue token with role |
| GET | `/auth/me` | yes | Current user |
| GET | `/task2-questions/random` | yes | Random active question (`task_type=task1|task2`) |
| POST | `/submissions` | yes | Submit essay, enforce task word minimum, evaluate, persist result |
| GET | `/submissions` | yes | Submission history (newest first) |
| GET | `/submissions/{id}` | yes | Submission detail |
| GET/POST/PATCH/DELETE | `/admin/questions*` | admin | Admin question CRUD + Task 1 image flow |
| POST | `/admin/questions/generate-context` | admin | Generate `task1_ai_context` JSON from image (`qwen3-vl:4b`) |

## Tests

```bash
cd backend
conda run -n prototyping pytest -q
```

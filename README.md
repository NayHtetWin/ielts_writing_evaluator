# IELTS Writing Evaluation (Task 1 + Task 2)

## Problem and Approach

- **Problem:** IELTS writing evaluation usually needs human 
examiners.
- **Approach:** Use rubric-driven LLM evaluation to generate 
structured feedback.
- **Goal:** Build a practical self-hosted platform for IELTS Task 1 
and Task 2 practice.

## Model Choices

- **Task 1 admin image understanding:** `qwen3-vl:4b`
  - Used in admin flow to analyze uploaded Task 1 images and generate structured context JSON.
- **Writing evaluation engine:** `qwen2.5:latest`
  - Used for scoring learner submissions against IELTS rubric criteria.

Both models are called through local **Ollama**.

## What This Project Includes

- Learner auth (register/login) with JWT.
- Task chooser (Task 1 / Task 2).
- Random active question retrieval.
- Timed writing sessions:
  - Task 1: 20 minutes, minimum 150 words.
  - Task 2: 40 minutes, minimum 250 words.
- AI evaluation output with overall band, criterion scores, and feedback.
- Submission history and detail view.
- Admin dashboard:
  - Question CRUD for Task 1 and Task 2.
  - Task 1 image upload + context generation.
  - Role-based access control (`learner`, `admin`, `superadmin`).

## Tech Stack

- **Frontend:** React, TypeScript, Vite, MUI, Emotion, React Router
- **Backend:** FastAPI, Uvicorn, SQLAlchemy (async), aiosqlite
- **Database:** SQLite (local development)
- **Auth/Security:** JWT (`python-jose`), password hashing (`passlib` + bcrypt)
- **AI Integration:** Ollama HTTP API via `httpx`
- **Testing:** pytest, pytest-asyncio

## Architecture

- `web-app/` - React client app for learner and admin interfaces.
- `backend/` - FastAPI service for auth, questions, submissions, evaluation, and admin APIs.
- `backend/app/data/ielts_rules.json` - Rule/rubric source used in evaluator prompts.

High-level flow:

1. Learner submits essay from frontend.
2. Backend validates task-specific constraints.
3. Backend loads rubric + question context.
4. Backend calls Ollama model for evaluation.
5. Backend stores submission + evaluation and returns result.

## Prerequisites

- Node.js + npm
- Python 3.11+ (or compatible with your local setup)
- Conda (recommended in this repo)
- Ollama installed and running

Pull required models:

```bash
ollama pull qwen2.5:latest
ollama pull qwen3-vl:4b
```

## Local Setup

### 1) Backend

```bash
cd backend
conda run -n prototyping pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set at least:

- `JWT_SECRET` (required, use a long random value)
- `OLLAMA_BASE_URL` (default: `http://localhost:11434`)
- `OLLAMA_MODEL=qwen2.5:latest`

Run backend:

```bash
cd backend
conda run -n prototyping uvicorn app.main:app --reload --port 8000
```

### 2) Frontend

```bash
cd web-app
npm install
```

Create `web-app/.env`:

```bash
VITE_API_BASE_URL=http://localhost:8000
```

Run frontend:

```bash
cd web-app
npm run dev
```

## Running Tests

Backend tests:

```bash
cd backend
conda run -n prototyping pytest -q
```

Frontend checks:

```bash
cd web-app
npm run build
npm run lint
```

## Default Local Demo Users (Optional)

Enable in `backend/.env`:

- `SEED_DEFAULT_SUPERADMIN=true` -> `superadmin@mail.com` / `password`
- `SEED_DEMO_USERS=true` -> `admin@mail.com` / `password`, `learner@mail.com` / `password`

Use only for local development.

## API Summary

- `POST /auth/register`
- `POST /auth/login`
- `GET /auth/me`
- `GET /task2-questions/random`
- `POST /submissions`
- `GET /submissions`
- Admin routes under `/admin/*` for question management and Task 1 context generation
## Notes and Limitations

- This project is optimized for local/self-hosted usage.
- Scores are AI-assisted and rubric-driven, not official IELTS examiner scores.
- Model quality depends on prompt/rubric quality and selected local model versions.

## Screenshots

### Task 1 Evaluation

![Task 1 evaluation result screen](./screenshots/evaluation.png)

### Admin image analysis with qwen3-vl:4b

![Admin Task1](./screenshots/task1_create.png)


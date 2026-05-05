# Backend Specification (Version_3.3)

## Document history

| Version | Focus |
|---------|--------|
| Version_2 | Auth, Task 2 questions, submissions, evaluations, records API |
| Version 2.5 | (Frontend-weighted; backend adds duration fields, optional Task 1 columns—see `proj_spec.md`) |
| Version_3 | **Admin APIs**, **role-based access**, **question CRUD**, Task 1 **image upload** + description, **seeded superadmin** |
| **Version_3.2** | **Task 1 learner evaluation** via Ollama; **`ielts_rules.json`** `tasks.task1` / `tasks.task2`; **`POST /submissions`** accepts **`question_id`** (aliases unchanged); **150** / **250** word minima; random question API returns **task_type**, **task1_image_url**; submission detail includes **`task1_image_url`** |
| **Version_3.3** | Admin Task 1 context helper endpoint: **`Generate Context`** flow calls **`qwen3-vl:4b`** with uploaded image and returns JSON to auto-fill **`task1_ai_context`** |

**Living changelog:** repository `changes.log`.

## 1) Backend Overview

- Stack: FastAPI + SQLAlchemy 2.x async + SQLite (`backend/`) (Postgres acceptable with same schema)
- Auth: email/password, bcrypt hashing, JWT access token (HS256)
- Core domains: auth, writing questions (Task 1 + Task 2), submissions, evaluations, records
- **Version_3:** **admin** domain — CRUD for `writing_questions`, **multipart** image ingest for Task 1, **`users.role`** for authorization
- AI provider: Ollama local endpoint with `qwen2.5:latest` for essay evaluation, plus `qwen3-vl:4b` for admin image context generation; evaluator selects **Task 1** vs **Task 2** rules and prompt shape from `app/services/model.py` + `app/data/ielts_rules.json`

## 2) Backend Scope

### 2.1 Learner (existing + 2.5 fields where implemented)

- `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
- `GET /task2-questions/random?task_type=task1|task2` — returns `id`, `question_text`, `task_type`, `task1_image_url`, `task1_visual_type`
- `POST /submissions` — body: **`question_id`** (or **`task2_question_id`** / **`prompt_id`**), `essay_text`, optional `writing_started_at`; **≥150** words if `task_type=task1`, **≥250** if `task2`; runs **Task 1** or **Task 2** Ollama prompt + rules block accordingly; Task 1 includes serialized **`task1_ai_context`** when present
- `GET /submissions`, `GET /submissions/{id}`
- Task 2 question seeding on first startup when table empty (may coexist with admin-created rows)

### 2.2 Admin (Version_3) — required

All admin routes: **`Depends(get_current_admin_user)`** (or equivalent), JWT must include **`role`** in `sub` payload or claims; **`401`** if missing/invalid token, **`403`** if authenticated but not `superadmin` / `admin`.

Suggested route prefix: **`/admin`** (no trailing slash ambiguity documented in OpenAPI).

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/admin/questions` | Paginated list; query params: `task_type`, `is_active`, `skip`, `limit` |
| `POST` | `/admin/questions` | Create Task 2 (JSON) or Task 1 (multipart: `image` file + `description` + optional `is_active`) |
| `GET` | `/admin/questions/{id}` | Single question including Task 1 image URL/path |
| `PATCH` | `/admin/questions/{id}` | Update text fields, `is_active`; Task 1 image replace via multipart or separate `POST .../image` |
| `POST` | `/admin/questions/generate-context` | Analyze Task 1 image with `qwen3-vl:4b`; return JSON for `task1_ai_context` auto-fill (no DB write) |
| `DELETE` | `/admin/questions/{id}` | Hard delete **or** `422` if FK references exist—match `proj_spec.md` §14.5 |

Optional (nice-to-have for dashboard tables):

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/admin/users` | Paginated users (email, role, created_at) — **superadmin-only** if subset roles introduced |
| `GET` | `/admin/submissions` | Read-only cross-user list for support (privacy-sensitive—gate behind env or superadmin only) |

### 2.3 Excluded (Version_3.3 unless reopened)

- Separate **Task 1-only** HTTP evaluation route (evaluation runs inside `POST /submissions` like Task 2)
- Direct multimodal grading during learner submission remains excluded. Version_3.3 adds only admin-side image-to-context extraction to assist authoring **`task1_ai_context`**.
- OAuth / SSO for admin

## 3) JWT and roles (Version_3)

- Access token payload includes at minimum: `sub` (user id or email—keep consistent with current implementation), **`role`** (`learner` | `admin` | `superadmin`).
- **Login response** for `superadmin@mail.com` returns same shape as learner login; frontend routes to `/admin` when `role` is admin class.
- **Register** (`POST /auth/register`): default **`role=learner`** only; no self-serve admin registration.

## 4) Seeded superadmin (Version_3)

- On startup (or Alembic data migration): if no user with email **`superadmin@mail.com`**, create one with bcrypt hash of **`password`** and **`role='superadmin'`**.
- If user exists, **do not** overwrite password (avoid wiping production changes).
- Env guard (recommended): `SEED_DEFAULT_SUPERADMIN=true` for local; default `false` in production, or use `ALLOW_DEFAULT_SUPERADMIN` per `proj_spec.md`.

## 5) Task 1 admin create — request shape

**Multipart** `POST /admin/questions`:

- `task_type` = `task1` (required)
- `description` (required) — maps to `writing_questions.question` **or** `task1_description` column if split in ORM
- `image`: file part, required on create
- `is_active`: optional boolean (default `true`)

**Persistence:**

- Store binary under configured upload directory (e.g. `backend/uploads/task1/{uuid}.ext`) or object storage; persist **relative URL** or **public path** in DB (e.g. `task1_image_url` / `image_path`).
- Serve images via `GET /static/...` or **`GET /admin/questions/{id}/image`** — choose one and document in `changes.log`.

**Validation:** MIME allowlist (`image/jpeg`, `image/png`, `image/webp`), max size (e.g. 5 MiB—tune in env `MAX_UPLOAD_MB`).

## 5.1) Task 1 context generation endpoint (Version_3.3)

**Multipart** `POST /admin/questions/generate-context`:

- `image`: file part, required
- Optional helper fields (if needed by prompt template): `description`, `task_type` (must resolve to `task1` if provided)

**Behavior:**

- Validate MIME/size using same upload policy as Task 1 create flow.
- Send image + strict JSON instruction prompt to **`qwen3-vl:4b`**.
- Enforce JSON object response; parse and validate before returning to client.
- Endpoint returns generated JSON payload only and **does not persist** question changes.
- Frontend writes response into form field **`task1_ai_context`**, then normal create/update endpoint persists.

**Response (example):**

```json
{
  "task1_ai_context": {
    "chart_type": "Bar Chart",
    "topic": "Car production by country in 2023",
    "data": [
      {"country": "Japan", "production_millions": 8.5},
      {"country": "Germany", "production_millions": 6.2},
      {"country": "USA", "production_millions": 10.1}
    ],
    "key_trends": "USA had the highest production. Germany had the lowest among the three."
  }
}
```

## 6) Task 2 admin create — request shape

**JSON** `POST /admin/questions`:

```json
{
  "task_type": "task2",
  "question": "Full prompt text…",
  "is_active": true
}
```

## 7) API errors (admin)

- `401` — missing/invalid JWT
- `403` — learner token on admin route
- `404` — question id not found
- `413` — upload too large (if supported)
- `422` — validation (empty description, missing image for Task 1 create, wrong MIME)
- `502` — model invocation/parsing failure while generating context from image

## 8) Data Model (Version_3 delta)

- `users`: add **`role`** `String(32)` NOT NULL DEFAULT `'learner'`
- `writing_questions`:
  - Task 1: **`task1_image_url`** (or `image_path`) **NOT NULL** when `task_type='task1'` at application validation layer; nullable in DB for migration ease **or** NOT NULL after backfill—pick one in migration notes
  - **`question`**: Task 2 full prompt; Task 1 may duplicate as short title or hold description—**spec alignment**: store **description** in `question` **or** dedicated column; admin API returns both **image URL** and **description** for Task 1

Existing:

- `essay_submissions`, `essay_evaluations` unchanged except prior 2.5 columns if present

## 9) Evaluation and learner flows

- **Task 2:** Same JSON output schema; rules from **`tasks.task2`** in `ielts_rules.json`.
- **Task 1:** Same JSON schema; **`criteria.task_response`** is scored as **Task Achievement**; rules from **`tasks.task1`**; prompt includes optional **`task1_ai_context`** JSON for factual checking.
- Admin CRUD does not invoke Ollama.

## 10) Security baseline (Version_3 additions)

- Admin routes require role check **after** JWT validation
- File uploads: randomized filenames, no executable extensions, store outside web root if using reverse-proxy static mapping
- CORS: admin SPA origin may match learner origin; no credential broadening
- **Never** log admin password; seed runs once

## 11) Environment variables (Version_3 additions)

| Variable | Purpose |
|----------|---------|
| `SEED_DEFAULT_SUPERADMIN` | If `true`, ensure seeded superadmin user exists |
| `UPLOAD_DIR` | Directory for Task 1 images (default under `backend/`) |
| `MAX_UPLOAD_MB` | Max image size for Task 1 |

Existing: `DATABASE_URL`, `JWT_SECRET`, `JWT_ALGORITHM`, `JWT_EXPIRES_MINUTES`, `OLLAMA_*`, `LOG_LEVEL`, `CORS_ORIGINS`.

## 12) Version_3 acceptance criteria (backend)

- Seeded **superadmin@mail.com** / **password** when seed flag enabled; login returns JWT with `role=superadmin`
- Non-admin JWT cannot call `/admin/*`
- CRUD for Task 2 questions via JSON; Task 1 via multipart with persisted image + description
- List endpoint supports filters and pagination
- Tests cover admin authz happy path + `403` for learner

## 13) Version_3.2 acceptance criteria (backend)

- `POST /submissions` evaluates **task1** and **task2** rows; word-count rules **150** / **250** enforced
- `GET /submissions/{id}` includes **`task1_image_url`** on the embedded question object when set
- Seed Task 1 rows (when DB empty) write tiny placeholder PNGs into **`UPLOAD_DIR`** and set **`task1_ai_context`** for offline-capable marking
- Pytest covers Task 1 random question + Task 1 submit happy path

## 14) Version_3.3 acceptance criteria (backend)

- `POST /admin/questions/generate-context` is admin-only and returns `403` for learner JWT.
- Endpoint uses **`qwen3-vl:4b`** for image analysis and returns JSON payload suitable for **`task1_ai_context`** field auto-fill.
- Endpoint validates MIME/size and returns `422` for invalid image input.
- Endpoint returns `502` when model output is not valid JSON or generation call fails.
- Endpoint does not write to DB; persistence happens only through existing create/update question APIs.
- Tests cover happy path, invalid image, learner unauthorized, and model-failure branch.

## 14) Open clarifications (sync with `proj_spec.md` §14.7)

Same items as product spec: admin login UX, role matrix, upload limits, storage backend, whether admin can list all submissions.

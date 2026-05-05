# Writing Evaluation - Project Specification (Version_3.3)

## Document history

| Version | Focus |
|---------|--------|
| Version_2 | Task 2 practice, auth, Ollama evaluation, My Records + detail API |
| Version 2.5 | Task chooser, standard records table, Task 2 forty-minute timer, writing duration fields, Task 1 DB groundwork |
| Version_3 | **Admin dashboard** (data tables), **CRUD** for Task 1 and Task 2 questions (Task 1: **image + description**), seeded **superadmin** account |
| **Version_3.2** | **Task 1 learner practice** (image + prompt, 20-minute timer, submit), **Task 1 Ollama evaluation** using **Task Achievement** rules; `ielts_rules.json` split **task1** / **task2**; **Task 2 minimum 250 words** (IELTS); submission body **`question_id`** (aliases: `task2_question_id`, `prompt_id`) |
| **Version_3.3** | Admin Task 1 authoring adds **`Generate Context`** button after image upload; backend uses **`qwen3-vl:4b`** to analyze image and return JSON that auto-fills **`task1_ai_context`** |

**Living changelog:** project root `changes.log` records spec and implementation milestones.

## 1) Product Overview

### 1.1 Name
Writing Evaluation

### 1.2 Description
Web app for IELTS Writing practice. **Version_3** added a **major admin surface** for question CRUD. **Version_3.2** adds full **learner Task 1**: choose Task 1, view image + instructions, **20-minute** countdown, submit **≥150 words**, receive **AI feedback** (same four criteria in API; first criterion is **Task Achievement** for Task 1). **Task 2** remains **≥250 words**, **40-minute** timer. **Version_3.3** improves admin Task 1 authoring: after uploading an image, admin can click **`Generate Context`** to call **`qwen3-vl:4b`** and auto-fill **`task1_ai_context`** JSON before save.

**Default bootstrap admin (seed):** email `superadmin@mail.com`, password `password`. Intended for **first-run / local development**; production must disable default password or force reset (see §14.6).

### 1.3 Current Architecture Status
This project is currently implemented with:
- React + TypeScript + Vite frontend
- Material Design 3 style UI using MUI + Emotion (theme-driven)
- FastAPI + SQLite backend (`backend/`) for auth, writing questions, submissions, and evaluation storage
- JWT access tokens (HS256) issued by backend; password hashing via bcrypt
- Server-side Ollama call from backend (`/api/generate`)
- Externalized IELTS scoring rules in `backend/app/data/ielts_rules.json` (**`tasks.task1`** and **`tasks.task2`**, May 2023–style public descriptors)
- No runtime dependency on Supabase

## 2) Scope

### 2.1 Version_2 baseline (unchanged behavior where not superseded)
- IELTS Writing Task 2: email/password auth, question load, 150+ word essay, AI evaluation (overall band + four criteria + feedback), persisted history, record detail view

### 2.2 Version 2.5 — Included

**Frontend**
- **Task selection page** (new route/screen after auth): user chooses **Task 1** or **Task 2** before entering the writing flow.
  - Task 2: existing practice + evaluation flow (possibly relocated behind this choice).
  - Task 1: **placeholder or minimal shell** acceptable in 2.5 (e.g. “Coming soon” or static copy) **unless** product decides otherwise in clarifications; database still accepts Task 1–shaped rows per §7.
- **My Records** (history): replace ad-hoc list layout with a **standard data table** component:
  - Use MUI `DataGrid` (Community) **or** `Table` + `TableHead` / `TableBody` with explicit column definitions—pick one and apply consistently (sortable columns where meaningful, stable column widths, numeric alignment for band/word count).
  - Columns (minimum): submitted time, task type (see §7), question snippet or id, word count, overall band (or “—” if failed/pending), status.
- **Task 2 timer**: fixed **countdown 40 minutes** (2,400 seconds) from when the user **starts** the Task 2 writing session (start event defined in §3.2). Timer visible during Task 2; at 00:00, UX policy in §3.2 applies.

**Backend / database**
- Persist **writing duration** on submission (see §7.4).
- **Prepare for Task 1** without requiring full Task 1 evaluation in 2.5 (see §7.5 and §13).

### 2.3 Version_3 — Included (admin)

- **Admin dashboard** (separate area from learner UI: dedicated route(s), e.g. `/admin`), built with same MUI stack; **navigation** between logical sections (overview optional, **questions**, optional **users/submissions** read-only tables if implemented).
- **Data tables** (standard grid/table pattern) for:
  - **Writing questions**: filter or column by `task_type` (`task1` | `task2`), `is_active`, `created_at`; actions: create, edit, toggle active, delete (soft vs hard—see §14.5).
  - **Task 1 create/edit form**: **image** (upload or replace) + **description** (required plain text or rich text—see §14.7); preview thumbnail in table where practical.
  - **Task 2 create/edit form**: prompt **question** text (same semantic as current `writing_questions.question`).
- **Authorization**: only users with **admin** (or **superadmin**) role access admin routes and APIs; learners cannot call admin endpoints.
- **Bootstrap user**: on application startup (or migration), ensure seeded **superadmin** exists per §1.2; idempotent upsert.

### 2.4 Excluded (Version_3.3 unless reopened)

- Full multimodal grading path that directly passes learner image bytes during submission evaluation remains excluded. Version_3.3 only adds admin-side image-to-context extraction to populate **`task1_ai_context`**.
- Human grading workflow
- Native mobile apps
- Full **server analytics** product (simple counts on dashboard optional nice-to-have, not required for V3 acceptance)

### 2.5 Prior exclusions (Version 2.5 text, still relevant where not superseded)
- Items in old §2.3 not contradicted above remain deferred (e.g. deep analytics).

## 3) User Flows (Version 2.5)

### 3.1 Auth Flow
Unchanged from Version_2: register/login, JWT in `localStorage`, `401` clears session.

### 3.2 Task selection → practice
1. After successful auth, user lands on **Choose task** page: **Task 1** | **Task 2**.
2. **Task 2**: navigate to existing Task 2 practice UI. On **first entry** into Task 2 editor for this attempt, frontend records `writing_started_at` (ISO timestamp, client clock) and starts **40:00 countdown**. Pausing tab/browser does not stop wall-clock countdown unless product chooses “active tab only” (default: **wall-clock**).
3. **Timer at zero**: spec default—**soft stop**: user may still submit (duration and overrun captured); alternative “hard block submit” requires explicit product sign-off in §13.
4. **Task 1** (**3.2**): full practice—random question, image + instructions, **20:00** timer, submit **≥150 words**, AI evaluation. On first entry, record `writing_started_at` like Task 2.

### 3.3 Submit (Task 1 and Task 2) with duration
1. On `POST /submissions`, client sends **`question_id`** (aliases **`task2_question_id`**, **`prompt_id`**), `essay_text`, and optional **`writing_started_at`**. Server loads `writing_questions` row and enforces **≥150 words** for `task1`, **≥250 words** for `task2`.
2. Server stores `submitted_at` (existing), computes **`writing_duration_seconds`** = `submitted_at - writing_started_at` (clamped to `>= 0`, cap e.g. 86,400 s if clock skew) when `writing_started_at` provided; otherwise `NULL`.
3. Evaluation flow unchanged after insert.

### 3.4 Records flow
1. `GET /submissions` returns rows including **task type**, **writing_duration_seconds** (nullable), and existing summary fields.
2. **My Records** renders the **standard data table**; row click still opens detail `GET /submissions/{id}`.

## 4) Functional Requirements (Version 2.5 deltas)

### 4.1 Task 2 timer
- Countdown duration: **40 minutes** fixed for Task 2.
- Display: `MM:SS` or `HH:MM:SS` if over one hour (should not occur for normal use).
- Start: when user opens Task 2 attempt after choosing Task 2 (single start per attempt; refresh page policy: **reset timer** vs **resume**—default **reset** unless §13 says resume via server session).

### 4.2 History table
- Accessible table semantics: header row, sort on `submitted_at` and `overall_band` at minimum.
- Mobile: horizontal scroll or column hiding strategy documented in implementation (no spec mandate).

### 4.3 API contract additions (summary)
- `POST /submissions` body: add optional `writing_started_at` (ISO 8601 datetime).
- `GET /submissions` item: add `task_type` (from joined question), `writing_duration_seconds` (`null` allowed).
- `GET /submissions/{id}`: include same duration and task metadata for detail header.

### 4.4 Evaluation and errors
Unchanged from Version_2 unless Task 1 introduces new codes later.

## 5) Frontend UI System

### 5.1 UI stack
Unchanged (MUI + Emotion, theme in `src/theme.ts`).

### 5.2 Component structure (Version 2.5 target)
- New: `src/components/task/TaskChoicePage.tsx` (or route module) for Task 1 / Task 2 cards or buttons.
- New: `src/components/practice/Task2Timer.tsx` (countdown, wired to session start).
- Records: refactor `RecordsListCard.tsx` (or successor) to **DataGrid** or **Table**-based implementation per §2.2.
- Routing: app shell gains a **post-auth default** to task chooser; deep link to `/practice/task2` optional.

### 5.3 Styling notes
- Timer: prominent but non-blocking (toolbar or sticky subheader); warn under 5 minutes (optional UX).

## 6) AI Evaluation Design (Version_3.2)

- **Provider:** Ollama (`/api/generate`, JSON mode), same pipeline as Task 2.
- **Rules file:** `ielts_rules.json` supplies **`tasks.task1`** or **`tasks.task2`** to the system prompt.
- **Task 1:** Examiner prompt includes task instructions, optional JSON **`task1_ai_context`** as “structured summary of the visual”, and candidate text. API still returns **`criteria.task_response`**; UI labels it **Task Achievement** for Task 1.
- **Task 2:** **`criteria.task_response`** = Task Response; minimum **250** words in rules and server validation.

## 7) Data Model (Version 2.5)

### 7.1 Existing tables (recap)
- `users (id, email unique, password_hash, created_at)`
- `writing_questions (id, task_type, question, is_active, created_at)`
- `essay_submissions (id, user_id, prompt_id -> writing_questions, essay_text, word_count, status, submitted_at)`
- `essay_evaluations (id, submission_id unique, …)`

### 7.2 Version 2.5 — `essay_submissions` additions
- **`writing_started_at`**: `DateTime(timezone=True)`, nullable. Set from client on submit (or from future “start session” endpoint if added).
- **`writing_duration_seconds`**: `Integer`, nullable. Server-computed from `writing_started_at` and `submitted_at` when both present; else `NULL`.

Indexes: optional composite `(user_id, submitted_at)` if list queries slow (measure first).

### 7.3 Task type visibility
- **Derived**: `task_type` read from `writing_questions` via `prompt_id` for API responses and table column—no denormalized column required in 2.5.

### 7.4 Semantics of “writing duration”
- Primary metric: **elapsed seconds** from declared start to submit.
- If client omits `writing_started_at`, store `NULL` duration (legacy rows).
- Timer UI and stored duration **should match** same start instant when client sends `writing_started_at`.

### 7.5 Database preparation for Task 1
Goal: same `essay_submissions` row shape serves Task 1 and Task 2; differentiation via `writing_questions.task_type = 'task1' | 'task2'`.

**Recommended migrations (2.5)**  
1. Add columns in §7.2.  
2. **`writing_questions` extensions for Task 1** (nullable until first Task 1 seed):
   - **`task1_visual_type`** `String(32)` nullable — enum-like: `chart`, `table`, `diagram`, `map`, `mixed`, `text_only`, etc. (exact enum TBD §13).
   - **`task1_image_url`** `String` nullable — URL or app-relative path to static asset; **or** replace with **`task1_image_blob_id`** if storing binaries later—pick one strategy in §13.
   - Optional: **`task1_rubric_version`** `String(16)` nullable for future evaluator versioning.

**Task 1 submissions (3.2):** minimum **150** words enforced on `POST /submissions`.

**No new table required** for 2.5 if Task 1 prompt stays one row per question; if “multi-part” prompts need structured JSON, add **`writing_questions.prompt_extras` JSON** nullable—decision in §13.

### 7.6 Version_3 — users and questions (admin)

- **`users`**: add **`role`** `String(32)` not null default `'learner'` — values at minimum `learner`, `superadmin` (and optionally `admin`). Seeded row `superadmin@mail.com` has `role='superadmin'`.
- **`writing_questions`**: Task 1 rows use **`task_type='task1'`**; require **`task1_image_url`** or **`image_path`** (implementation name in backend spec) for stored asset reference plus **`question`** or dedicated **`task1_description`** for learner-facing description—**one pair** (image + description) mandatory on create via admin API.

## 8) System Architecture
Same as Version_2; optional future: `POST /writing-sessions` to register start server-side—**not** required for 2.5 if client sends `writing_started_at` on submit.

## 9) Security and Privacy
Unchanged. If `writing_started_at` is client-supplied, server validates parseable datetime and reasonable skew (reject future-dated starts > few minutes).

## 10) Performance and Reliability
Data table must handle **typical** user history sizes (hundreds of rows) without UI lock; virtualize if using DataGrid with large sets.

## 11) Acceptance Criteria (Version 2.5)

- After login, user sees **Task 1 / Task 2** choice before Task 2 practice.
- Task 2 screen shows **40-minute countdown** from session start; submit path still works per §3.2 default.
- Successful Task 2 submits persist **`writing_duration_seconds`** (and optionally `writing_started_at`) when client provides start time.
- **My Records** uses a **standard data table** with defined columns including task type and duration when present.
- API list/detail expose new fields; migrations applied (Alembic preferred per §12).
- DB extended per §7.5 for Task 1 question metadata (columns nullable; no breaking change to Task 2).
- Builds/tests pass (`web-app` build, backend pytest).

## 12) Next Planned Changes (backlog)
1. Alembic migrations (replace or supplement `create_all` on startup)
2. Postgres for non-local deployment
3. Telemetry for evaluator latency/failures
4. Optional **multimodal** evaluation if a vision-capable model is integrated

## 14) Version_3 — Admin (detailed)

### 14.1 Personas
- **Learner**: existing registered user; no admin APIs.
- **Superadmin / Admin**: can sign in (same auth stack or dedicated admin login—see §14.7); JWT or session must carry **role** so middleware can enforce admin-only routes.

### 14.2 Admin dashboard — UI
- **Layout**: app shell with sidebar or top tabs: **Questions** (required), optional **Users**, **Submissions** (read-only aggregate/list for support).
- **Questions table**: columns at minimum — `id`, `task_type`, short preview of description/question, `is_active`, `created_at`, image thumbnail for `task1`, row actions (Edit, Deactivate/Activate, Delete if allowed).
- **Forms**: validation before save; Task 1 cannot save without **description** and **image** (after first upload); Task 2 cannot save without non-empty question body.
- **Task 1 context generation (Version_3.3)**:
  - Show **`Generate Context`** button once a Task 1 image is selected/uploaded in create/edit form.
  - On click, disable button and show loading state while frontend calls backend generation API.
  - On success, returned JSON is auto-written to **`task1_ai_context`** field.
  - If generation fails, show error and keep manual editing path available (admin can type/paste JSON).

### 14.8 Task 1 generated context JSON (Version_3.3)
- Generation target is concise, factual JSON for evaluator grounding.
- Baseline shape example (other keys allowed for non-chart visuals):
```json
{
  "chart_type": "Bar Chart",
  "topic": "Car production by country in 2023",
  "data": [
    {"country": "Japan", "production_millions": 8.5},
    {"country": "Germany", "production_millions": 6.2},
    {"country": "USA", "production_millions": 10.1}
  ],
  "key_trends": "USA had the highest production. Germany had the lowest among the three."
}
```
- Admin may edit generated JSON before saving question.

### 14.3 Task 1 question content model (Version_3 canonical)
- **`image`**: stored as **server-managed file** (path or URL returned by API) **or** object storage key—implementation detail in `backend_spec.md`; not long base64 in DB in production.
- **`description`**: stored in DB (e.g. `writing_questions.question` or dedicated `task1_description` column—align with `backend_spec.md`); shown to learner beside/below image in future learner UI.
- Existing nullable Task 1 columns from 2.5 may be **consolidated**: prefer one image reference field + description field for clarity.

### 14.4 Task 2 question content model
- Same as today: single **prompt text** column; admin UI edits that field; `task_type='task2'`.

### 14.5 Deletion and safety
- Prefer **soft delete** or `is_active=false` over hard delete if submissions reference `prompt_id` FK; if hard delete allowed, DB `ON DELETE RESTRICT` or block when submissions exist—pick one in implementation and document in `changes.log`.

### 14.6 Security — default superadmin
- Seed credentials are **high risk** if exposed on public networks.
- Requirements: document in `.env.example` flag such as `ALLOW_DEFAULT_SUPERADMIN=true` (default **false** in production builds), or require password change on first login when `ENV=production`.
- Rate-limit admin login same as learner login.

### 14.7 Open decisions (clarify with product)
1. **Admin entry**: shared login page with role-based redirect vs `/admin/login` only for admins?
2. **Roles**: only `superadmin` seed, or also `admin` role with same powers / subset (e.g. questions only)?
3. **Image constraints**: max upload size, allowed MIME (`image/png`, `image/jpeg`, `image/webp`), virus scan / none?
4. **Storage**: local `uploads/` vs S3-compatible bucket?
5. **Admin visibility of learner data**: read-only list of all submissions / PII export—yes/no?
6. **Description field**: plain text only vs markdown vs rich editor?

## 13) Clarifications needed (Task 1 and timer edge cases)

Please confirm or adjust:

1. **Task 1 UI** (**resolved in 3.2**): full editor + AI evaluation; optional future: save draft without submit.
2. **Task 1 stimulus**: Store **image URL** only, **text-only** description in `question`, or **both**? Any requirement for user-uploaded images?
3. **Timer at 00:00**: Keep **soft** (warn, still allow submit) vs **hard** (disable submit until new attempt)?
4. **Refresh / navigation away** during Task 2: Reset 40 minutes, or persist attempt server-side and resume timer?
5. **`task1_visual_type` enum**: Final list of allowed values (affects validation and seeds).
6. **Task 1 vision**: Optional future upgrade (current: text + `task1_ai_context` only).

## 15) Acceptance Criteria (Version_3)

- Seeded **superadmin@mail.com** / **password** works for admin login when seed path enabled (local dev).
- Admin UI reachable only for admin-role users; learners receive `403` on admin APIs.
- Admin can **list** questions in a **data table**, **create** and **update** Task 2 text questions and Task 1 **image + description** questions; toggle **is_active** per row or form.
- Uploaded Task 1 images are **retrievable** by learner-facing APIs when Task 1 practice ships (or by admin preview immediately).
- `changes.log` updated when behavior or contract changes ship.
- `backend_spec.md` Version_3 sections implemented and tested; `web-app` build and backend pytest pass.

## 16) Acceptance Criteria (Version_3.2)

- After login, learner can open **Task 1**, load a random active question, see **image** (when URL present) and instructions, use **20-minute** timer, submit **≥150 words**, and receive **evaluation** persisted like Task 2.
- **Task 2** submit rejects responses under **250 words**; **Task 1** rejects responses under **150 words**.
- **My Records** and detail show **task type**; detail shows **Task 1** stimulus image when `task1_image_url` is stored; first criterion label **Task Achievement** for Task 1 in UI.
- `ielts_rules.json` documents **task1** and **task2** rule sets; evaluator loads the correct block per submission.
- `web-app` production build and backend **pytest** pass.

## 17) Acceptance Criteria (Version_3.3)

- In admin Task 1 create/edit form, **`Generate Context`** appears after image upload/selection.
- Clicking **`Generate Context`** calls backend generation API that uses **`qwen3-vl:4b`** and returns valid JSON for **`task1_ai_context`**.
- On success, frontend auto-fills **`task1_ai_context`** field; admin can still modify JSON before save.
- On generation error, UI keeps manual **`task1_ai_context`** editing available and shows non-blocking failure state.
- Saved Task 1 question persists edited/generated **`task1_ai_context`** and existing Task 1 evaluation flow can consume it.

---

*End of Version_3.3 specification.*

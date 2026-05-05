# Writing Evaluation Web App

Frontend app for IELTS Writing Task 1 + Task 2 learner flows and admin
question management. Uses FastAPI backend in [`../backend`](../backend) for
auth, questions, submissions, and AI evaluation via Ollama.

## Environment

Create `web-app/.env`:

```bash
VITE_API_BASE_URL=http://localhost:8000
```

## Local Development

```bash
npm install
npm run dev
```

The frontend expects the FastAPI backend to be running on the URL configured by
`VITE_API_BASE_URL` (default `http://localhost:8000`). See
[`../backend/README.md`](../backend/README.md) for backend setup.


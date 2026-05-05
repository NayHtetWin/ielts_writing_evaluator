import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.staticfiles import StaticFiles

from sqlalchemy import text

from app.api.error_handlers import register_error_handlers
from app.api.middleware import request_id_middleware
from app.api.routes import admin_questions as admin_questions_routes
from app.api.routes import auth as auth_routes
from app.api.routes import prompts as prompts_routes
from app.api.routes import submissions as submissions_routes
from app.core.config import get_settings
from app.core.db import async_session_maker, engine
from app.core.logging import configure_logging
from app.models import Base  # noqa: F401 -- registers models on Base.metadata
from app.services.seed import seed_demo_users, seed_initial_writing_questions, seed_superadmin

logger = logging.getLogger(__name__)


# v2.5: columns added to existing tables. `create_all` is a no-op for pre-existing
# tables, so on dev DBs created before v2.5 we have to ALTER. All new columns are
# nullable, so ADD COLUMN is SQLite-safe and idempotent when guarded by PRAGMA.
_V25_EXPECTED_COLUMNS: dict[str, dict[str, str]] = {
    "essay_submissions": {
        "writing_started_at": "ALTER TABLE essay_submissions ADD COLUMN writing_started_at DATETIME",
        "writing_duration_seconds": "ALTER TABLE essay_submissions ADD COLUMN writing_duration_seconds INTEGER",
    },
    "writing_questions": {
        "task1_visual_type": "ALTER TABLE writing_questions ADD COLUMN task1_visual_type VARCHAR(32)",
        "task1_image_url": "ALTER TABLE writing_questions ADD COLUMN task1_image_url VARCHAR",
        "task1_rubric_version": "ALTER TABLE writing_questions ADD COLUMN task1_rubric_version VARCHAR(16)",
        "task1_ai_context": "ALTER TABLE writing_questions ADD COLUMN task1_ai_context TEXT",
    },
}

_V3_EXPECTED_COLUMNS: dict[str, dict[str, str]] = {
    "users": {
        "role": "ALTER TABLE users ADD COLUMN role VARCHAR(32) DEFAULT 'learner'",
    },
}


async def _ensure_v25_columns(conn) -> None:
    for table, cols in _V25_EXPECTED_COLUMNS.items():
        result = await conn.execute(text(f"PRAGMA table_info({table})"))
        existing = {row[1] for row in result.fetchall()}
        for column, ddl in cols.items():
            if column not in existing:
                await conn.execute(text(ddl))
                logger.info("Added column %s.%s for v2.5 migration", table, column)


async def _ensure_v3_columns(conn) -> None:
    for table, cols in _V3_EXPECTED_COLUMNS.items():
        result = await conn.execute(text(f"PRAGMA table_info({table})"))
        existing = {row[1] for row in result.fetchall()}
        for column, ddl in cols.items():
            if column not in existing:
                await conn.execute(text(ddl))
                logger.info("Added column %s.%s for v3 migration", table, column)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await _ensure_v25_columns(conn)
            await _ensure_v3_columns(conn)
        async with async_session_maker() as session:
            await seed_initial_writing_questions(session)
            await seed_superadmin(session)
            await seed_demo_users(session)
        logger.info("Application startup complete.")
    except Exception:
        logger.exception("Lifespan startup failed")
        raise
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Writing Evaluation API",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(request_id_middleware)
    register_error_handlers(app)

    upload_path = settings.upload_dir_path
    upload_path.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/static/task1",
        StaticFiles(directory=str(upload_path)),
        name="task1_uploads",
    )

    app.include_router(auth_routes.router)
    app.include_router(prompts_routes.router)
    app.include_router(submissions_routes.router)
    app.include_router(admin_questions_routes.router)

    @app.get("/health", tags=["meta"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()

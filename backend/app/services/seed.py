import json
import logging
import shutil
from pathlib import Path
from typing import Any, cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.user import User
from app.models.writing_question import WritingQuestion

_SUPERADMIN_EMAIL = "superadmin@mail.com"
_SUPERADMIN_PASSWORD = "password"

# SEED_DEMO_USERS: local-dev accounts (same password; never overwritten if row exists)
_DEMO_PASSWORD = "password"
_DEMO_USERS: list[tuple[str, str]] = [
    ("admin@mail.com", "admin"),
    ("learner@mail.com", "learner"),
]

logger = logging.getLogger(__name__)

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_SAMPLE_DIR = _BACKEND_ROOT / "sample"
_TASK1_SAMPLE_PATH = _SAMPLE_DIR / "task1_sample.json"

_INITIAL_TASK2_QUESTIONS: list[str] = [
    "Some people believe that unpaid community service should be a compulsory part of high school programs. To what extent do you agree or disagree?",
    "Many people think remote work will replace office work in the future. Discuss both views and give your opinion.",
    "In many countries, the number of people learning English is increasing rapidly. Why is this trend happening, and what effects does it have?",
    "Some people think governments should invest more in public transport than in building new roads. To what extent do you agree or disagree?",
    "Many people believe that children should learn financial management at school. Do you agree or disagree?",
    "In many countries, people are moving away from rural areas to cities. What problems does this cause, and what solutions can you suggest?",
]


def _visual_slug_from_sample_type(type_str: str) -> str:
    t = (type_str or "").strip().lower()
    if "table" in t:
        return "table"
    return "chart"


def _task1_learner_prompt(visual_slug: str, topic_line: str) -> str:
    """Build full Task 1 instructions from sample topic line + IELTS boilerplate."""
    topic = topic_line.strip().rstrip(".")
    lower = topic.lower()
    if lower.startswith("the "):
        inner = topic[4:].strip().rstrip(".")
        core = f"the {inner}"
    else:
        core = topic
    if visual_slug == "table":
        opener = f"The table below shows {core}"
    else:
        opener = f"The chart below shows {core}"
    if not opener.endswith("."):
        opener += "."
    return (
        f"{opener} Summarise the information by selecting and reporting the main features, "
        "and make comparisons where relevant. Write at least 150 words."
    )


def _resolve_sample_image_path(image_url: str) -> Path:
    raw = (image_url or "").strip()
    if not raw:
        raise ValueError("Task 1 sample entry missing image_url")

    p = Path(raw)
    if p.is_absolute() and p.is_file():
        return p

    rel = raw.replace("\\", "/")
    if rel.startswith("backend/sample/"):
        rel = rel[len("backend/sample/") :]
    candidate = _SAMPLE_DIR / rel
    if candidate.is_file():
        return candidate
    fallback = _SAMPLE_DIR / Path(rel).name
    if fallback.is_file():
        return fallback
    raise FileNotFoundError(
        f"Sample image not found for {image_url!r} (tried {_SAMPLE_DIR / rel} and {fallback})"
    )


def _load_task1_entries_from_sample() -> list[dict[str, Any]]:
    if not _TASK1_SAMPLE_PATH.is_file():
        raise FileNotFoundError(f"Missing Task 1 sample file: {_TASK1_SAMPLE_PATH}")
    data = json.loads(_TASK1_SAMPLE_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("task1_sample.json must be a JSON object")
    out: list[dict[str, Any]] = []
    for key in sorted(data.keys()):
        item = data[key]
        if isinstance(item, dict):
            out.append(item)
    return out


def _materialize_task1_seed_rows(upload_dir: Path) -> list[dict[str, Any]]:
    """Copy sample images into UPLOAD_DIR and build DB row dicts (task1_ai_context from JSON)."""
    upload_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for item in _load_task1_entries_from_sample():
        type_str = str(item.get("type", ""))
        visual_slug = _visual_slug_from_sample_type(type_str)
        topic_line = str(item.get("question", "")).strip()
        question_text = _task1_learner_prompt(visual_slug, topic_line)
        src = _resolve_sample_image_path(str(item.get("image_url", "")))
        dest_name = src.name
        dest = upload_dir / dest_name
        if not dest.exists() or dest.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dest)
            logger.info("Copied Task 1 sample image to %s", dest)
        ai_ctx = item.get("ai_context")
        rows.append(
            {
                "question": question_text,
                "task1_visual_type": visual_slug,
                "task1_image_url": f"/static/task1/{dest_name}",
                "task1_ai_context": ai_ctx,
            }
        )
    return rows


async def _count_by_task_type(session: AsyncSession, task_type: str) -> int:
    stmt = select(func.count()).select_from(WritingQuestion).where(
        WritingQuestion.task_type == task_type
    )
    result = await session.execute(stmt)
    return int(result.scalar_one() or 0)


async def seed_initial_writing_questions(session: AsyncSession) -> int:
    inserted = 0

    if await _count_by_task_type(session, "task2") == 0:
        for text in _INITIAL_TASK2_QUESTIONS:
            session.add(WritingQuestion(task_type="task2", question=text, is_active=True))
        inserted += len(_INITIAL_TASK2_QUESTIONS)
        logger.info("Seeded %d initial task2 writing questions.", len(_INITIAL_TASK2_QUESTIONS))

    if await _count_by_task_type(session, "task1") == 0:
        settings = get_settings()
        task1_rows = _materialize_task1_seed_rows(settings.upload_dir_path)
        for item in task1_rows:
            session.add(
                WritingQuestion(
                    task_type="task1",
                    question=str(item["question"]),
                    is_active=True,
                    task1_visual_type=str(item["task1_visual_type"]),
                    task1_image_url=str(item["task1_image_url"]),
                    task1_ai_context=cast(Any, item["task1_ai_context"]),
                )
            )
        inserted += len(task1_rows)
        logger.info("Seeded %d initial task1 writing questions from sample data.", len(task1_rows))

    if inserted:
        await session.commit()
    return inserted


async def seed_superadmin(session: AsyncSession) -> bool:
    """Create default superadmin when SEED_DEFAULT_SUPERADMIN=true; idempotent; never overwrites password."""
    settings = get_settings()
    if not settings.seed_default_superadmin:
        return False

    result = await session.execute(select(User).where(User.email == _SUPERADMIN_EMAIL))
    if result.scalar_one_or_none() is not None:
        return False

    user = User(
        email=_SUPERADMIN_EMAIL,
        password_hash=hash_password(_SUPERADMIN_PASSWORD),
        role="superadmin",
    )
    session.add(user)
    await session.commit()
    logger.info("Seeded default superadmin user %s (SEED_DEFAULT_SUPERADMIN).", _SUPERADMIN_EMAIL)
    return True


async def seed_demo_users(session: AsyncSession) -> int:
    """Create admin@mail.com and learner@mail.com when SEED_DEMO_USERS=true; idempotent; never overwrites password."""
    settings = get_settings()
    if not settings.seed_demo_users:
        return 0

    inserted = 0
    for email, role in _DEMO_USERS:
        result = await session.execute(select(User).where(User.email == email))
        if result.scalar_one_or_none() is not None:
            continue
        session.add(
            User(
                email=email,
                password_hash=hash_password(_DEMO_PASSWORD),
                role=role,
            )
        )
        await session.commit()
        inserted += 1
        logger.info("Seeded demo user %s (role=%s, SEED_DEMO_USERS).", email, role)
    return inserted

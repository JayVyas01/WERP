# WERP Phase 1 — Handoff Brief for New Session

## Your job

Execute the WERP Phase 1 implementation plan using the `superpowers:subagent-driven-development` skill. Follow the plan exactly — do not improve, refactor, or add features beyond what is written. Commit after every task.

Read these two files before starting:
- **Plan:** `docs/superpowers/plans/2026-09-18-werp-phase1-implementation.md`
- **Spec:** `docs/superpowers/specs/2026-09-18-werp-architecture-design.md`

---

## What this project is

WERP is a WhatsApp-first GST invoice management system for Indian small businesses. A shopkeeper photographs a GST invoice, sends it on WhatsApp, and WERP extracts the data, tracks inventory, and answers business questions — no app install required.

**Phase 1 scope (what you are building):**
- Shared Python library (`shared/`) with Pydantic schemas and service contracts
- AI service (`services/ai/`) — invoice extraction, intent classification, NL query
- Backend service (`services/backend/`) — WhatsApp webhook, database, pipelines

---

## What already exists in the repo

```
src/schemas/invoice.py       — rich Pydantic Invoice schema (Task 2 moves this to shared/)
src/extraction/prompt.py     — extraction prompt and validation helpers (superseded by Task 5)
migrations/001_core_schema.sql — PostgreSQL schema with RLS + pgcrypto
docs/superpowers/specs/      — architecture design document
```

Do not delete `src/` until Task 2 explicitly moves it. After Task 2 is committed, `src/` is no longer needed.

---

## Key decisions — do not change these

These were made deliberately. If something looks wrong, check the spec before changing it.

| Decision | What | Why |
|---|---|---|
| AI model | `gemini-1.5-flash` | Cost — cheap, fast, multimodal; user has existing Gemini API key |
| Service communication | Sync HTTP/REST | MVP simplicity — async queue added at scale |
| Templates | `TEMPLATES_ENABLED=false` in Phase 1 | Not enough data yet — collect first, build later |
| Training logs | Always write to `extraction_logs` | Needed for future model fine-tuning |
| Storage | S3-compatible (MinIO locally, Supabase in prod) | Same boto3 code, only `.env` changes |
| DB | PostgreSQL with RLS | Every query scoped to `business_id` — security requirement |
| OCR | Tesseract always runs first | Free, data stays on-premise, feeds template detection |
| Intent classification | Rules first, Gemini fallback | 85-90% of messages handled free |
| NL queries | Menu-driven first, Gemini SQL fallback | Free for standard queries, AI for freetext |
| Timeouts | Configurable via env vars (Option B) | Tune in prod without code changes |

---

## Tech stack

- Python 3.12, FastAPI, SQLAlchemy 2.0 async, Pydantic v2
- `google-generativeai` SDK, `pytesseract`, `Pillow`, `httpx`, `pydantic-settings`
- `redis[asyncio]`, `asyncpg`, `boto3`
- Tests: `pytest`, `pytest-asyncio`, `respx`, `testcontainers[postgres]`, `fakeredis`

---

## Environment setup

```bash
# Copy env template
cp .env.example .env

# Start local infrastructure (PostgreSQL + Redis + MinIO)
docker compose up -d

# Install shared library
cd shared && pip install -e .

# Install AI service
cd services/ai && pip install -e ".[dev]"

# Install backend service
cd services/backend && pip install -e ".[dev]"
```

System package required for OCR:
```bash
# macOS
brew install tesseract

# Ubuntu/Debian
apt install tesseract-ocr tesseract-ocr-eng
```

---

## How to run the services

```bash
# AI service (port 8001)
cd services/ai && uvicorn src.ai_service.main:app --reload --port 8001

# Backend service (port 8000)
cd services/backend && uvicorn src.backend.main:app --reload --port 8000
```

---

## Test commands

```bash
make test               # unit tests only (fast, no external deps)
make test-integration   # + real PostgreSQL via testcontainers
make test-ai            # + real Gemini API (costs money, needs GEMINI_API_KEY)
```

---

## Critical: Task 0 — test infrastructure setup (do this before Task 1)

The plan does not include `conftest.py` files. Without them, tests crash on import because `pydantic-settings` tries to read missing env vars. **Before executing Task 1, create these four files:**

### `shared/tests/conftest.py`
```python
import os
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
os.environ.setdefault("ENCRYPTION_MASTER_KEY", "0" * 64)
os.environ.setdefault("STORAGE_ACCESS_KEY", "minioadmin")
os.environ.setdefault("STORAGE_SECRET_KEY", "minioadmin")
```

### `services/ai/tests/conftest.py`
```python
import os
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
os.environ.setdefault("ENCRYPTION_MASTER_KEY", "0" * 64)
os.environ.setdefault("GEMINI_API_KEY", "test-key-not-real")
os.environ.setdefault("STORAGE_ACCESS_KEY", "minioadmin")
os.environ.setdefault("STORAGE_SECRET_KEY", "minioadmin")
```

### `services/backend/tests/conftest.py`
```python
import os
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
os.environ.setdefault("ENCRYPTION_MASTER_KEY", "0" * 64)
os.environ.setdefault("WHATSAPP_VERIFY_TOKEN", "test-token")
os.environ.setdefault("WHATSAPP_ACCESS_TOKEN", "test-access")
os.environ.setdefault("WHATSAPP_PHONE_NUMBER_ID", "test-phone-id")
os.environ.setdefault("WHATSAPP_WEBHOOK_SECRET", "test-secret")
os.environ.setdefault("GEMINI_API_KEY", "test-key-not-real")
os.environ.setdefault("STORAGE_ACCESS_KEY", "minioadmin")
os.environ.setdefault("STORAGE_SECRET_KEY", "minioadmin")
```

### `services/backend/tests/integration/conftest.py`
```python
import pytest
from testcontainers.postgres import PostgresContainer
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from backend.db.models import Base
from backend.dependencies import get_redis
from backend.db.connection import get_db_session
from backend.main import app

@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:16-alpine") as pg:
        yield pg

@pytest.fixture(scope="session")
async def test_engine(postgres_container):
    url = postgres_container.get_connection_url().replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()

@pytest.fixture
async def db_session(test_engine):
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with factory() as session:
        yield session

@pytest.fixture
async def fake_redis():
    return FakeRedis()

@pytest.fixture(autouse=True)
def override_dependencies(db_session, fake_redis):
    app.dependency_overrides[get_db_session] = lambda: db_session
    app.dependency_overrides[get_redis] = lambda: fake_redis
    yield
    app.dependency_overrides.clear()
```

### Also add to each service's `pyproject.toml` under `[project.optional-dependencies] dev`:
```toml
"fakeredis>=2.0",
```

### Also add to each service's `pyproject.toml`:
```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
```
Without `asyncio_mode = "auto"`, every async test will silently pass without actually running.

### Commit Task 0 before anything else:
```bash
git add services/ shared/
git commit -m "test: add conftest.py fixtures and test infrastructure setup"
```

---

## How tests work without real Supabase, WhatsApp, or Gemini

The code never has Supabase-specific code — it uses standard PostgreSQL (`asyncpg`) and standard S3 (`boto3`). Tests substitute:

| Real service | Test substitute | Needs Docker? |
|---|---|---|
| Supabase PostgreSQL | testcontainers PostgreSQL | Yes |
| Supabase Storage | `MagicMock` (unit) / MinIO docker-compose (manual) | No for unit tests |
| Upstash Redis | `fakeredis` (in-memory) | No |
| Meta WhatsApp API | `respx` HTTP mock | No |
| Google Gemini API | `MagicMock` + `AsyncMock` (unit/integration) | No |
| Google Gemini API | Real key via `GEMINI_API_KEY` (ai tests only) | No |

**Unit tests need nothing running.** `make test` works on any machine with Python + Docker for testcontainers.

**Integration tests need Docker** (testcontainers starts PostgreSQL automatically).

**AI tests need `GEMINI_API_KEY`** set to a real key. Set it in `.env` and run `make test-ai`.

---

## Rules for execution

1. **Follow the plan exactly.** The code in the plan is what to write — do not improve it.
2. **TDD strictly.** Write the failing test first, run it to confirm it fails, then implement.
3. **Commit after every task.** The plan has a commit step — do not skip it.
4. **Environment errors ≠ code errors.** If a test fails because Tesseract is not installed, fix the environment. Do not change the code to work around missing system packages.
5. **Do not upgrade dependencies.** Use the exact versions in `pyproject.toml`.
6. **Do not add comments** unless the plan explicitly includes them.
7. **If a task's test passes before you write the implementation**, the test is wrong — fix the test first.
8. **`GEMINI_API_KEY` is needed for tasks 5-6** (AI service endpoints). Integration tests mock the API — only `tests/ai/` tests need real keys.

---

## What to do if something breaks

- **Test fails unexpectedly:** Read the error carefully. Check if it's an import issue (wrong path), environment issue (missing package), or logic issue (wrong code). Fix the root cause.
- **Import errors on `werp_shared`:** Run `pip install -e shared/` from the repo root.
- **Database errors in integration tests:** testcontainers starts its own PostgreSQL — no manual setup needed. If it hangs, check Docker is running.
- **AI service returns 422:** The request body doesn't match the Pydantic model — check field names match `ExtractionRequest` in `shared/werp_shared/contracts.py`.

---

## Git branch

Work on the `dev` branch. Do not merge to `main`.

```bash
git checkout dev
```

---

## When you are done

After Task 11 passes (smoke test — both services healthy, all tests green), report:
1. Which tasks completed successfully
2. Any tasks that had to deviate from the plan (what and why)
3. Final `pytest` output summary
4. Any issues left open for the next session

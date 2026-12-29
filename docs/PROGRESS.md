# WERP — progress, code map and architecture

A running document: add a dated entry to the **Progress log** whenever something lands, and keep
**Known limitations** and **Next steps** current. Last updated **2026-11-11** (branch `dev`).

## Status at a glance

| Area | State |
|---|---|
| Invoice upload over WhatsApp — photo, digital PDF, scanned PDF | Working; verified end to end in Docker |
| Extraction (OCR + Gemini, schema-enforced) | Working; 3/3 sample invoices extracted exactly (confidence 0.98–1.0) |
| Confirm / Skip, inventory and supplier updates | Working; inventory totals verified against line items |
| Menu queries (1–5, English/Hinglish phrases) | Working |
| Free-text questions (Gemini writes SQL) | Working, but **not safe for multiple businesses yet**; see limitations |
| Duplicate detection, webhook signature check, message de-duplication | Working |
| Full stack in Docker (`docker compose up -d --build`) | Working |
| Tests | 74 passing: 67 unit + 7 against a real Postgres built from `migrations/` |
| Real WhatsApp (Meta) | Code ready; needs your Meta app, tokens and a public URL (notebook Part 2) |

## Progress log

**2026-09-18 — Phase 1 plan.** Architecture spec (`docs/superpowers/specs/`) and an 11-task
implementation plan (`docs/superpowers/plans/`). AI provider switched from Anthropic to Gemini.

**2026-09-18 → 09-19 — Phase 1 build.** Shared library, AI service (extract / classify / query),
backend (webhook, repositories, invoice / confirm / query pipelines). A final whole-branch review
found two bugs that were fixed: menu-query SQL parameters and line items not being saved.

**2026-11-11 — PDF support, Docker, real-world fixes.**
- **PDF and document uploads.** WhatsApp *document* messages are now accepted. The AI service reads
  a PDF's text layer if it has one; otherwise it renders up to 5 pages and runs OCR. The original
  file always goes to Gemini with its real type. Unsupported files and failed downloads get a reply
  instead of silence.
- **OCR moved fully into the AI service.** The backend no longer imports AI-service code, so each
  service runs in its own container.
- **Docker.** Both services have images; Compose runs Postgres, Redis, storage, AI and backend and
  creates the storage bucket. MinIO no longer publishes images, so local S3 storage is SeaweedFS.
- **Gemini.** Moved from the end-of-life `google-generativeai` to `google-genai`. All calls go
  through `gemini.py`: JSON output with the invoice schema enforced, thinking disabled, retries on
  server errors, and a wait-and-retry on short per-minute quota limits. The default model is
  `gemini-3.5-flash` (1.5 is retired). If it is overloaded (503), too slow (504) or out of quota
  (429), the call falls back to `gemini-2.5-flash`, then `gemini-3.6-flash`.
- **Bugs found by running for real** (all fixed, all now covered by tests):
  - The extraction prompt referenced a JSON schema that was never sent, so real Gemini
    responses never validated.
  - The confirmation message read a field that doesn't exist, so it crashed after every
    successful extraction.
  - The Python models disagreed with the SQL schema: enum columns made CONFIRM crash, and the
    missing cess and round-off columns broke the totals check. Integration tests now build the
    database from `migrations/*.sql`, so this kind of drift fails a test.
  - Menu numbers 1–5 went to Gemini SQL generation instead of the ready-made queries.
  - Query answers were raw Python output, and empty totals gave a blank reply.
- **Local testing tools.** An opt-in `POST /dev/simulate` endpoint runs a message through the
  real pipeline and returns the bot's replies. There is a sample invoice generator and an
  end-to-end notebook (`notebooks/werp_testing.ipynb`).

## How it fits together

```
 WhatsApp user ──► Meta Cloud API ──► POST /webhook/whatsapp  (backend :8000)
                                         │ verify HMAC signature, skip already-seen message IDs (Redis)
 notebook / curl ──► POST /dev/simulate ─┤  (local only: same pipeline, replies returned, not sent)
                                         ▼
                              pipeline/dispatch.py  — what does this message need?
          ┌──────────────────────────────┼───────────────────────────────┐
     photo / PDF                  text: CONFIRM, SKIP…               text: question / 1–5
          ▼                              ▼                               ▼
 pipeline/invoice.py           pipeline/confirm.py              pipeline/query.py
  1 store original file         mark invoice confirmed           POST /query (AI) → SQL
    (S3: SeaweedFS / Supabase)  add line items to inventory      run SQL scoped to the business
  2 POST /extract (AI) ───┐     update supplier totals           format rows as text
  3 duplicate check       │                                      
  4 save pending invoice  │     (text is first sent to POST /classify to decide which branch)
    + line items          │
  5 reply with summary +  │
    CONFIRM/EDIT/SKIP     ▼
                AI service :8001 — extraction.py
                 text layer (PDF) or OCR (Tesseract) → detect billing software
                 → Gemini with file + OCR text + Invoice JSON schema → validate → check totals
```

A business is identified by the SHA-256 hash of the sender's WhatsApp number; every query and
row is scoped to that `business_id`. Uploaded invoices are stored as
`invoices/<business_id>/<message_id>.<pdf|jpg|png|webp>`.

## File map

### `shared/` — the `werp-shared` package used by both services

| File | What's in it |
|---|---|
| `werp_shared/schemas/invoice.py` | Pydantic `Invoice`, `Party`, `LineItem`… — the GST invoice model; Gemini fills exactly this schema |
| `werp_shared/contracts.py` | Request/response models between backend and AI service; `UPLOAD_EXTENSIONS` (accepted file types) |
| `werp_shared/validators/` | GSTIN format check; invoice total arithmetic check |
| `werp_shared/config.py` | Settings common to both services (DB, Redis, storage, encryption key) |

### `services/ai/` — AI service (FastAPI, port 8001)

| File | What's in it |
|---|---|
| `ai_service/main.py` | App setup, `/health`, mounts the three routers |
| `ai_service/extraction.py` | `POST /extract`: get text (OCR/PDF), call Gemini with the invoice schema, validate, flag bad totals |
| `ai_service/ocr.py` | `extract_text()`: PDF text layer → else render pages + Tesseract; billing-software detection |
| `ai_service/classify.py` | `POST /classify`: rules for commands and menu numbers, Gemini for everything else (multilingual) |
| `ai_service/query.py` | `POST /query`: 5 menu queries (by number or phrase), else Gemini-generated SQL + safety check |
| `ai_service/gemini.py` | The only place that calls Gemini: JSON mode, schema, timeouts, retries, quota waits, model fallback |
| `ai_service/config.py` | `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODELS`, token limits |
| `Dockerfile` | Python 3.12 + Tesseract |

### `services/backend/` — backend (FastAPI, port 8000)

| File | What's in it |
|---|---|
| `backend/main.py` | App setup, `/health` (checks the DB), mounts the webhook and (if enabled) dev routers |
| `backend/webhook/router.py` | `GET /webhook/whatsapp` (Meta verification), `POST /webhook/whatsapp` (signature, de-dup, media download) |
| `backend/webhook/simulate.py` | `POST /dev/simulate` — local testing without Meta; only mounted when `DEV_ENDPOINTS_ENABLED=true` |
| `backend/webhook/models.py` | Parses Meta's webhook payload; media ID and MIME type for images and documents |
| `backend/webhook/verifier.py` | HMAC-SHA256 signature check |
| `backend/pipeline/dispatch.py` | Decides what each message needs: upload, command or query |
| `backend/pipeline/invoice.py` | Upload flow: store file → extract → duplicate check → save pending → confirmation message |
| `backend/pipeline/confirm.py` | CONFIRM / SKIP / EDIT on the latest pending invoice; updates inventory and suppliers |
| `backend/pipeline/query.py` | Runs the query SQL for the business and formats the answer |
| `backend/db/models.py` | SQLAlchemy models — must match `migrations/001_core_schema.sql` |
| `backend/db/repositories/` | Data access for businesses, invoices (+ line items), inventory, parties (suppliers) |
| `backend/db/connection.py` | Async engine and session |
| `backend/services/ai_client.py` | HTTP client for the AI service, with timeouts |
| `backend/services/storage.py` | S3 client for invoice files |
| `backend/messaging/sender.py` | `WhatsAppSender` (Meta API) and `RecordingSender` (collects replies for `/dev/simulate`) |
| `backend/dependencies.py` | Shared Redis, AI, storage and sender clients |
| `backend/config.py` | WhatsApp tokens, AI service URL and timeouts, `DEV_ENDPOINTS_ENABLED` |

### Everything else

| Path | What's in it |
|---|---|
| `migrations/001_core_schema.sql` | The database schema: tables, enums, CHECK constraints, indexes, row-level-security policies |
| `docker-compose.yml` | The whole local stack; host ports overridable with `WERP_*_PORT` |
| `notebooks/werp_testing.ipynb` | End-to-end test notebook: Part 1 local, Part 2 real WhatsApp |
| `scripts/make_sample_invoices.py` | Writes 3 synthetic invoices (digital PDF, scanned PDF, photo) + `expected.json` |
| `samples/` | Put your own invoices here (git-ignored) |
| `docs/superpowers/` | Original spec, implementation plan and handoff brief (historical) |
| `docs/architecture.md` | Long-term product architecture (all three phases) |
| `src/` | Legacy pre-Phase-1 code, superseded by `shared/`; safe to delete |

## External tools and services

| Tool | Used for | Local (Docker) | Production | Configured by |
|---|---|---|---|---|
| **PostgreSQL 16** | All business data | `postgres` container, port 5432 | Supabase Postgres | `DATABASE_URL` |
| **Redis 7** | Remembering processed WhatsApp message IDs (24 h) | `redis` container, port 6379 | Upstash Redis | `REDIS_URL` |
| **S3-compatible storage** | Original invoice files | SeaweedFS, S3 API on 8333, file browser on 8888 | Supabase Storage | `STORAGE_*` |
| **Google Gemini API** | Reading invoices, classifying messages, writing SQL for free-text questions | Your API key | Same, paid tier recommended | `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODELS` |
| **Tesseract OCR** | Text from photos and scanned PDFs | Installed in the AI image | Same | — |
| **pypdfium2** | Reading PDF text layers and rendering PDF pages | Python package | Same | — |
| **Meta WhatsApp Cloud API** | Receiving messages and media, sending replies | Needs a public URL (e.g. ngrok) | Same | `WHATSAPP_*` |
| **Docker / Compose** | Running everything locally | — | Any container host | `docker-compose.yml` |

**Gemini free-tier limits** apply per model: 5 requests per minute and 20 per day. Each invoice
upload and each free-text message is one request. Menu numbers and buttons are free. Real usage
needs billing enabled.

## Known limitations

Ordered roughly by how much they matter before real users.

1. **Free-text SQL is not tenant-safe.** Gemini writes the SQL and the only check is that it
   mentions `business_id`, so a crafted question could read another business's data. Fix: let
   Gemini choose from named, parameterised queries instead of writing SQL.
2. **Row-level security is defined but inactive.** The app connects as a superuser and never
   sets `app.current_business_id`, so the database doesn't enforce tenant isolation.
3. **Slow work happens inside the webhook request.** Extraction takes 5–10 s. If Meta retries,
   the de-dup key is already set, so a failed attempt is never retried. This should move to a
   background job.
4. **The AI service has no authentication.** Don't expose port 8001.
5. **Suppliers are stored with their GSTIN as their name**, so "Top suppliers" shows GSTINs.
   The seller's name is extracted but not saved on the invoice.
6. **The "KEEP BOTH" button on duplicates does nothing**, and EDIT only replies with instructions.
7. **Inventory average cost is overwritten** with the last rate instead of a weighted average.
8. **GSTIN validation is format-only**; the check digit isn't verified.
9. Minor: `datetime.utcnow()` deprecation warnings; legacy `src/` folder.

## Next steps

1. **Decide how to land `dev`**: merge into `main` or open a pull request.
2. **Enable Gemini billing**, or list models with free quota left in `GEMINI_FALLBACK_MODELS`.
3. **Test with real invoices**: notebook Part 1 with your files in `samples/`, then Part 2 on
   WhatsApp.
4. **Before onboarding a second business:** fix limitations 1–3.
5. **Product gaps:** supplier names (5), KEEP BOTH / EDIT flows (6), weighted average cost (7).

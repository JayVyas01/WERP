# WERP — WhatsApp ERP for Indian SMBs

A WhatsApp-first invoice and inventory system for Indian small businesses. Send a GST invoice on
WhatsApp, as a photo or a PDF. WERP reads every field, asks you to confirm, keeps inventory and
supplier totals up to date, and answers questions about your business.

No app to install. No training needed. Just WhatsApp.

```
You send an invoice (photo or PDF) on WhatsApp
        ↓
WERP reads it (OCR / PDF text + Gemini) and shows you what it found
        ↓
You tap CONFIRM, EDIT or SKIP
        ↓
Invoice saved · inventory updated · supplier totals updated
        ↓
Ask: "1" (monthly spend), "4" (inventory) or "is mahine kitna kharcha hua"
```

Current status, a file-by-file code map, the architecture and known limitations are in
**[docs/PROGRESS.md](docs/PROGRESS.md)**.

---

## Quick start (Docker)

**You need:** Docker Desktop, and a Gemini API key from <https://aistudio.google.com/apikey>.

1. Create your config and add the Gemini key:

   ```bash
   cp .env.example .env
   ```

   Then set `GEMINI_API_KEY=` in `.env`. Leave the `WHATSAPP_*` values as they are until you
   connect real WhatsApp.

2. Build and start everything (Postgres, Redis, storage, AI service, backend):

   ```bash
   make up
   ```

3. Check it's healthy:

   ```bash
   curl localhost:8000/health
   ```

   Expected: `{"status":"ok","service":"backend","checks":{"database":"ok"}}`

| What | Where |
|---|---|
| Backend API (WhatsApp webhook, `/dev/simulate`) | http://localhost:8000 — interactive docs at `/docs` |
| AI service | http://localhost:8001/docs |
| Stored invoice files | http://localhost:8888/buckets/invoices/ |
| Postgres | `docker compose exec postgres psql -U postgres werp` |

If a port is already taken on your machine (e.g. another Postgres on 5432), set
`WERP_POSTGRES_PORT=5433` (or `WERP_REDIS_PORT`, `WERP_S3_PORT`, `WERP_FILER_PORT`) in `.env`.

Other commands: `make logs` (follow logs), `make down` (stop), `make reset` (stop and **delete**
the local database and stored files).

---

## Using WERP

### What you can send

| You send | WERP replies |
|---|---|
| An invoice **photo**, or a **PDF** sent as a document | "Invoice received", then a summary (supplier, number, total, items) with **CONFIRM / EDIT / SKIP** |
| **CONFIRM** (or YES) | Saves the invoice, adds the items to inventory, updates the supplier's totals |
| **SKIP** | Discards the pending invoice |
| **1** | Spend this month |
| **2** | Top 5 suppliers |
| **3** | GST liability this quarter |
| **4** | Current inventory |
| **5** | Recent invoices |
| A question in English, Hindi or Hinglish, e.g. *"is mahine kitna kharcha hua"* | The matching answer; questions outside the menu are answered with Gemini-written SQL |
| The same invoice twice | "This looks like a duplicate" |
| Any other file type (zip, docx…) | "Please send the invoice as a PDF or a photo" |

Accepted uploads: PDF (digital or scanned, first 5 pages), JPG, PNG, WebP.

### Try it without WhatsApp

`POST /dev/simulate` runs a message through exactly the same pipeline as WhatsApp and returns the
bot's replies instead of sending them. It's for local use only, enabled by `DEV_ENDPOINTS_ENABLED`.

```bash
curl -s localhost:8000/dev/simulate -H 'Content-Type: application/json' -d '{"phone": "919900000001", "text": "hello"}'
```

To upload a file, send it base64-encoded with its type:
`{"phone": "...", "file_b64": "...", "mime_type": "application/pdf"}`.

### End-to-end test notebook

`notebooks/werp_testing.ipynb` walks through everything with real invoices:

- **Part 1 (no WhatsApp):** health, extraction quality, upload → confirm, what's in the database,
  an automatic inventory check, queries, duplicates, webhook security, stored files.
- **Part 2 (real WhatsApp):** Meta setup checklist, credential checks, then you message the bot
  from your phone while the notebook shows what was stored.

```bash
pip install -r notebooks/requirements.txt
```

```bash
make notebook
```

Put your own invoices in `samples/` (git-ignored). `make samples` creates three synthetic ones
(digital PDF, scanned PDF, photo) along with their expected values.

### Connect real WhatsApp

1. Create a Meta app with the **WhatsApp** product at <https://developers.facebook.com>.
2. Put its credentials in `.env`:
   - `WHATSAPP_ACCESS_TOKEN`
   - `WHATSAPP_PHONE_NUMBER_ID`
   - `WHATSAPP_WEBHOOK_SECRET` (the app's *App Secret*)
   - `WHATSAPP_VERIFY_TOKEN` (any string you choose)

   Then run `make up` again.
3. Expose the backend over HTTPS, e.g. `ngrok http 8000`.
4. In Meta's *WhatsApp → Configuration*, set the webhook to `https://<your-url>/webhook/whatsapp`
   with your verify token, then subscribe to **messages**.
5. Add your own number as a test recipient and send the bot a message.

Notebook Part 2 checks each of these steps for you. Set `DEV_ENDPOINTS_ENABLED=false` on any
server reachable from the internet.

### Gemini limits

Each invoice upload and each free-text question is one Gemini request; menu numbers and buttons
are free. The free tier allows **5 requests per minute and 20 per day per model**. Short
per-minute limits are waited out automatically. Once the daily limit is used up, uploads reply
"Processing slow right now" (the `ai` logs show `429 RESOURCE_EXHAUSTED`).

When a model is overloaded (`503 UNAVAILABLE`), too slow (`504 DEADLINE_EXCEEDED`) or out of
quota, the request moves on to the next model in `GEMINI_FALLBACK_MODELS`
(default `gemini-2.5-flash,gemini-3.6-flash`). Each model has its own free quota, so the chain
also raises the daily limit. Enable billing for real use.

---

## Development

### Local Python setup

The services run in Docker, but tests and the notebook run from a local virtualenv (Python 3.12+).
Tesseract (`brew install tesseract`) is only needed to run the AI service outside Docker.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e "services/ai[dev]" -e "services/backend[dev]"
pip install --no-deps --force-reinstall -e shared
```

The last line makes `werp-shared` editable, so changes in `shared/` take effect immediately.

### Tests and lint

```bash
make test
```

```bash
make test-integration
```

```bash
make lint
```

- `make test` runs the unit tests: no network, Gemini mocked.
- `make test-integration` builds a throwaway Postgres in Docker from `migrations/*.sql`.

The packages are tested separately because their `tests/` folders share a module name.

### Project layout

```
shared/            werp-shared: invoice schema, service contracts, validators
services/ai/       AI service — OCR, PDF reading, Gemini extraction/classification/queries
services/backend/  backend — WhatsApp webhook, pipelines, database, storage
migrations/        PostgreSQL schema (applied automatically on first `make up`)
notebooks/         end-to-end test notebook
scripts/           sample invoice generator
docs/              PROGRESS.md (status, code map), architecture, original spec and plan
```

### Configuration

All settings come from environment variables; `.env.example` lists them with comments. The ones
you'll touch:

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODELS` | Gemini access, main model (default `gemini-3.5-flash`) and models to fall back to |
| `WHATSAPP_*` | Meta Cloud API credentials and webhook secrets |
| `DEV_ENDPOINTS_ENABLED` | Turns on `/dev/simulate`; never enable in production |
| `ENCRYPTION_MASTER_KEY` | 64 hex characters, reserved for field-level encryption |
| `WERP_*_PORT` | Host ports if the defaults clash |

## Tech stack

| Component | Technology |
|---|---|
| Language / API | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async) |
| Database | PostgreSQL 16 with CHECK constraints and row-level-security policies |
| Cache | Redis (WhatsApp message de-duplication) |
| File storage | S3-compatible: SeaweedFS locally, Supabase Storage in production |
| OCR / PDF | Tesseract, pypdfium2 |
| AI | Google Gemini (`google-genai`) |
| Messaging | Meta WhatsApp Cloud API |
| Runtime | Docker / Docker Compose |

## GST handling

**Built:**
- GSTIN format validation
- Intra-state (CGST + SGST) vs inter-state (IGST) detection, enforced by the database
- Invoice totals checked within ₹1, including cess and round-off
- Line-item HSN/SAC codes must be 4–8 digits
- e-Invoice IRN and e-Way bill columns in the schema

**Planned:**
- GSTIN check-digit verification
- HSN validation against the CBIC master list
- GSTR-1 / GSTR-3B preparation and Tally export (Phase 2)

## License

Proprietary. All rights reserved.

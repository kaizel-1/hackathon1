# PulseMail AI — Integration Plan

## 1. Existing Repo Summary
- **Backend**: `backend/main.py` (FastAPI), `backend/database.py` (SQLite `email_intelligence.db` with 325 legacy email rows), `backend/nlp_engine.py` (Scikit-learn `TfidfVectorizer` + `LogisticRegression` + rule-based urgency), `backend/schemas.py`, `backend/seed_data.py`.
- **Frontend**: `frontend/index.html` (React 18 + Tailwind CSS CDN + Babel Standalone sequential loader), `frontend/app.js`, and 8 modular components in `frontend/components/`.

## 2. Files to Add or Touch
### New Files
- **Configs**: `config/categories.yaml`, `config/senders.yaml`, `config/routing.yaml`
- **Data & Reports**: `data/labelled_emails.jsonl`, `data/splits.json`, `reports/evaluation.md`, `reports/evaluation.json`
- **Backend Modules**:
  - `backend/config_loader.py` (YAML + DB sync for categories, senders, routing)
  - `backend/extractor.py` (span-aware extraction for references, people/orgs, resolved ISO dates/times, structured actions)
  - `backend/urgency.py` (prefix-stripped, itemized `{rule, points, evidence}` urgency scorer + threshold tuner)
  - `backend/linker.py` (thread/normalized-subject/reference/TF-IDF similarity linker + `email_links` builder)
  - `backend/routing.py` (routing rules + clean `next_steps` sentence builder)
  - `backend/ml/__init__.py`, `backend/ml/train.py` (`python -m backend.ml.train`, saves model artifact to `backend/ml/model.joblib`)
  - `backend/evaluation/__init__.py`, `backend/evaluation/run.py` (`StratifiedGroupKFold` evaluation, baselines, reports)
- **Frontend New Views (no links added to existing screens)**:
  - `frontend/components/ReviewPage.js` (accessible via `/review/:emailId` and `?view=review&emailId=...`)
  - `frontend/components/EvaluationPage.js` (accessible via `/evaluation` and `?view=evaluation`)
- **Tests & Docs**: `tests/test_integration.py`, `docs/CHANGELOG-integration.md`, `docs/ui-baseline/`

### Existing Files Touched (Additive Only)
- `requirements.txt`: pin `pyyaml` and `pytest` (and `joblib` already installed with scikit-learn).
- `backend/database.py`: additive `CREATE TABLE IF NOT EXISTS categories (...)` and `CREATE TABLE IF NOT EXISTS email_links (...)`.
- `backend/nlp_engine.py`: delegate to configurable categories, `extractor`, `urgency`, and `routing` while preserving `engine.analyze(...)` return keys; update generated `explanation` and `recommended_next_action` wording per rules 4 & 6.
- `backend/main.py`: add `GET /api/categories`, `PUT /api/categories`, `GET /api/emails/{id}/review`, `GET /api/evaluation/latest`, and SPA route fallbacks for `/review/{email_id}` and `/evaluation` (serving `frontend/index.html`). All existing endpoints, parameters, and response fields remain intact.
- `frontend/index.html`: add `ReviewPage.js` and `EvaluationPage.js` to the sequential loader.
- `frontend/app.js`: detect `/review/:id`, `/evaluation`, or `?view=review|evaluation` on load and render the new read-only/review component when matched; otherwise render the exact existing app shell unchanged.
- `README.md`: append an `## Integration notes` section at the end without modifying existing sections.

## 3. New Database Tables (Additive)
- `categories`: `name TEXT PRIMARY KEY`, `description TEXT`, `keywords TEXT` (JSON), `example_phrases TEXT` (JSON), `default_department TEXT`, `default_priority TEXT`, `enabled INTEGER NOT NULL DEFAULT 1`, `updated_at TEXT`.
- `email_links`: `id INTEGER PRIMARY KEY AUTOINCREMENT`, `source_email_id INTEGER NOT NULL`, `target_email_id INTEGER NOT NULL`, `reason TEXT NOT NULL`, `score REAL`, `created_at TEXT`.

## 4. New API Endpoints (Additive)
- `GET /api/categories` — list all categories from runtime `categories` table.
- `PUT /api/categories` — validate (unique names, >= 2 enabled), update `categories` table, and write `config/categories.yaml`.
- `GET /api/emails/{id}/review` — return category + reason, span-annotated extraction, itemized urgency breakdown, related emails, and routing + next steps.
- `GET /api/evaluation/latest` — return `reports/evaluation.json`.

## 5. UI-Impact Check
- **Existing screens**: ZERO layout, spacing, color, font, icon, static copy, route, or navigation changes. No buttons or nav links are added to existing screens.
- **Email Detail view**: Existing `Inbox.js` detail panel does not have dedicated slots for span-highlighted body, itemized urgency breakdown table, related email links, or routing metadata; therefore, per Requirement 7, we add `/review/:emailId` without modifying `Inbox.js`.
- **Conclusion**: Plan does not alter any existing screen. Safe to proceed.

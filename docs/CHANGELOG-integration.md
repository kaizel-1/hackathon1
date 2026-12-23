# PulseMail AI — Integration Changelog

## 1. New & Modified Files
### New Files
- **Configs**:
  - `config/categories.yaml` — default category definitions, keywords, example phrases, default department/priority, and `enabled` flag.
  - `config/senders.yaml` — VIP sender patterns, roles, departments, and urgency boosts.
  - `config/routing.yaml` — category × priority routing rules (`queue`, `department`, `sla_hours`).
- **Dataset, Splits & Reports**:
  - `data/labelled_emails.jsonl` — 320 distinct labelled emails (>= 30 per category; Critical 8.1%, High 18.1%, Normal 45.0%, Low 28.8%; ~15% multi-message threads; reference numbers; relative dates; people/orgs; promotions/newsletters; borderline cases).
  - `data/splits.json` — reproducible `StratifiedGroupKFold` (`seed=42`, grouped by `thread_id` or `id`) train/test split (256 train / 64 test).
  - `reports/evaluation.md` & `reports/evaluation.json` — held-out test metrics, 5-fold grouped CV, baselines, confusion matrices, extraction/linking P/R, and top 10 misclassifications.
- **Backend Modules**:
  - `backend/config_loader.py` — YAML loader + runtime SQLite `categories` table sync & validation.
  - `backend/extractor.py` — span-aware extraction (`start`, `end`, `text`) for reference numbers, people/organizations (`spacy_en_core_web_sm` if available else `rule_based_fallback`), ISO-resolved dates/times (`deadline` vs `event`), and compound-split requested actions `{verb, object, due, owner, evidence_span}`.
  - `backend/urgency.py` — prefix-stripped (`Re:`, `Fwd:`, `[tags]`, `(Ref #...)`), itemized `{rule, points, evidence}` urgency scorer whose points sum strictly to `urgency_score`, plus training-split threshold tuner.
  - `backend/linker.py` — quote-stripped email linker (`same_thread_id`, `in_reply_to`, `same_normalized_subject`, `shared_reference`, `tfidf_near_duplicate`, `tfidf_similarity_plus_context`) and `email_links` table builder.
  - `backend/routing.py` — routing lookup + clean `next_steps` sentence builder (never emits `"before by"`, `"before within"`, or `"before before"`).
  - `backend/ml/__init__.py`, `backend/ml/build_dataset.py`, `backend/ml/train.py`, `backend/ml/model.joblib` — dataset generator, trainer (`python -m backend.ml.train`), and persisted TF-IDF + LogisticRegression artifact.
  - `backend/evaluation/__init__.py`, `backend/evaluation/run.py` — offline grouped evaluation runner.
- **Frontend Pages (no links added to existing navigation)**:
  - `frontend/components/ReviewPage.js` — single-email deep review at `/review/:emailId` (and `?view=review&emailId=...`) with body span highlighting.
  - `frontend/components/EvaluationPage.js` — read-only evaluation dashboard at `/evaluation` (and `?view=evaluation`).
- **Tests, Backups & Docs**:
  - `tests/test_integration.py` — 7 pytest tests (extractor, urgency breakdown, dataset similarity/uniqueness, legacy linker clusters, split reproducibility, routing grammar, new API endpoints).
  - `backups/email_intelligence_20261223_005605.db` — pre-migration database backup.
  - `docs/integration-plan.md`, `docs/CHANGELOG-integration.md`.

### Modified Files (Additive Only)
- `requirements.txt` — pinned `pyyaml==6.0.5`, `pytest==9.2.0`, `joblib>=1.4.0`.
- `backend/database.py` — added `CREATE TABLE IF NOT EXISTS categories` and `CREATE TABLE IF NOT EXISTS email_links`.
- `backend/nlp_engine.py` — integrated configurable categories (with mismatch fallback to keyword rules), `extractor`, `urgency`, and `routing` while preserving all existing `analyze()` return keys.
- `backend/main.py` — synced `categories` and populated `email_links` at startup; added `GET /api/categories`, `PUT /api/categories`, `GET /api/emails/{id}/review`, `GET /api/evaluation/latest`, and SPA routes `/review/{email_id}` and `/evaluation`.
- `frontend/index.html` — added `ReviewPage.js` and `EvaluationPage.js` to the sequential Babel loader.
- `frontend/app.js` — added `RootRouter` to dispatch `/review/:id`, `/evaluation`, or `?view=review|evaluation`; existing `<App />` shell is unchanged.
- `README.md` — appended `## Integration notes` section without modifying existing sections.

## 2. Database Tables & Columns Added
- `categories`: `name` (PK), `description`, `keywords`, `example_phrases`, `default_department`, `default_priority`, `enabled`, `updated_at`.
- `email_links`: `id` (PK), `source_email_id` (FK), `target_email_id` (FK), `reason`, `score`, `created_at`.
- Existing tables (`emails`, `tasks`, `suggested_actions`, `activity_logs`, `notifications`, `settings`) and all 325 legacy rows were preserved untouched.

## 3. Visible Text Changes
Per Hard Rule 5, the only visible text changes on existing screens are **generated** strings from `EmailIntelligenceEngine`:
- **Generated `explanation`**: Now generated directly from the itemized urgency breakdown (`Classified as <Category> with <Priority> priority (urgency <Score>/100). Breakdown: ...`).
- **Generated `recommended_next_action`**: Now produced by `routing.build_next_steps(...)` as complete sentences with normalized deadline phrasing (`due by EOD`, `due within 24 hours`, etc.), never pasting raw email sentences or `"before by"`/`"before within"`/`"before before"`.

## 4. UI/UX & Screenshot Comparison
- **Baseline vs Post-Integration**: Verified all 7 existing screens (`Dashboard`, `Smart Inbox`, `Email Detail`, `Workflow & Tasks`, `Email Analysis Lab`, `Priority Analytics`, `Activity History`, `Settings`) in both **Light Mode** and **Dark Mode** after all edits. Zero layout, spacing, color, font, icon, navigation, or static copy regressions; zero console errors or failed network requests.
- **New Routes**: Verified `/review/1` (span highlighting, extraction, urgency breakdown, routing, 8 related emails) and `/evaluation` (caveats, summary cards, per-class metrics, confusion matrices, top 10 misclassifications) in the browser with zero console errors.

## 5. Pending Approval
- **Linking new routes in existing navigation**: Per Hard Rule 4, `/review/:emailId` and `/evaluation` are not linked from existing screens or buttons; ready to link if you approve.
- **Replacing legacy inbox rows with `data/labelled_emails.jsonl`**: Legacy 325 rows remain in `emails` untouched per Data Safety rules.

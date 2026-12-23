# PulseMail AI — Intelligent Email Intelligence, Priority Prediction & Workflow Orchestration

A full-stack AI-powered email intelligence web application built for a college hackathon. It automatically analyzes incoming emails, classifies them into 7 categories, predicts 4-level priority with human-readable explanations, extracts deadlines and action items, and orchestrates a human-in-the-loop workflow.

## Tech Stack
- **Frontend**: React.js 18, Tailwind CSS, JavaScript (JSX), Lucide Icons
- **Backend**: Python, FastAPI, Uvicorn, Pydantic
- **AI & NLP**: Scikit-learn (`TfidfVectorizer` + `LogisticRegression`) + domain urgency/sender/deadline NLP extraction & rule-based fallback
- **Database**: SQLite (`email_intelligence.db`) pre-seeded with **325 realistic sample emails**

## Quick Start
```powershell
# 1. Activate virtual environment (or install requirements)
.\venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Then open `http://127.0.0.1:8000` in your browser.

## Key Features
1. **Executive Dashboard**: 7 KPI cards (Total, Critical, High, Normal, Low, Pending Tasks, Deadlines), Priority & Category charts, Top Priority Emails, Upcoming Deadlines.
2. **Smart Inbox**: Search by sender/subject/body, filter by priority/category/starred/unread, sort by date/urgency/priority, mark read/unread, star emails, manual priority override, and editable suggested replies.
3. **Workflow & Tasks**: Extracted To-Do list with completion tracking, custom task creation, and Human-in-the-Loop Suggested Actions Queue (Approve / Reject).
4. **Intelligent Email Analysis Lab**: Paste any email subject & body (or use 1-click demo presets) to view all 8 AI intelligence outputs in real time.
5. **Priority Analytics & Activity History**: AI acceptance rate, task completion rate, Category × Priority matrix, and full audit log.
6. **Settings & Dark Mode**: Profile customization, AI sensitivity controls, dark mode toggle, and 1-click demo dataset reset.

## Integration notes

Run these commands in order (PowerShell on Windows):

```powershell
# 1. Install pinned dependencies
.\venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Back up SQLite database
$ts = Get-Date -Format 'yyyyMMdd_HHmmss'
Copy-Item .\email_intelligence.db ".\backups\email_intelligence_$ts.db"

# 3. Run additive DB migrations & sync config/categories.yaml
.\venv\Scripts\python.exe -c "from backend.database import init_db; from backend.config_loader import sync_categories_from_yaml; init_db(); sync_categories_from_yaml()"

# 4. Train classifier & tune urgency thresholds on training split
.\venv\Scripts\python.exe -m backend.ml.train

# 5. Run grouped evaluation and generate reports/evaluation.{md,json}
.\venv\Scripts\python.exe -m backend.evaluation.run

# 6. Run the app
.\venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

New routes (not linked from existing navigation):
- Single-email deep review: `http://127.0.0.1:8000/review/1` (or `/?view=review&emailId=1`)
- Offline evaluation report: `http://127.0.0.1:8000/evaluation` (or `/?view=evaluation`)

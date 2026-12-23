import json
import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import Body, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .auth import (
    create_access_token,
    ensure_default_demo_user,
    get_current_user_optional,
    get_current_user_required,
    hash_password,
    verify_password,
)
from .config_loader import get_runtime_categories, sync_categories_from_yaml, update_runtime_categories
from .database import get_db, init_db
from .extractor import extract_all
from .integrations.gmail_oauth import (
    build_gmail_auth_url,
    get_gmail_status,
    handle_gmail_callback,
    send_via_gmail,
    sync_gmail_emails,
)
from .integrations.imap_smtp import (
    connect_imap_account,
    list_imap_accounts,
    send_via_smtp,
    sync_imap_emails,
)
from .linker import rebuild_inbox_links_table
from .nlp_engine import engine
from .routing import get_routing_decision
from .schemas import (
    ActionDecisionRequest,
    ActionSendRequest,
    EmailAnalyzeRequest,
    EmailAnalyzeResponse,
    EmailUpdateRequest,
    ImapConnectRequest,
    ImapSyncRequest,
    PriorityUpdateRequest,
    SettingsUpdateRequest,
    TaskCreateRequest,
    TaskUpdateRequest,
    UserLoginRequest,
    UserRegisterRequest,
)
from .seed_data import seed_database

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
REPORTS_JSON = Path(__file__).resolve().parent.parent / "reports" / "evaluation.json"


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _row_to_email(row) -> dict:
    d = dict(row)
    d["keywords"] = json.loads(d["keywords"]) if d.get("keywords") else []
    d["deadlines"] = json.loads(d["deadlines"]) if d.get("deadlines") else []
    d["action_items"] = json.loads(d["action_items"]) if d.get("action_items") else []
    d["is_read"] = bool(d["is_read"])
    d["is_starred"] = bool(d["is_starred"])
    d["priority_overridden"] = bool(d["priority_overridden"])
    return d


def _backfill_structured_fields():
    with get_db() as conn:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT id, sender_name, subject, body, received_at, category, priority FROM emails WHERE extracted_json IS NULL OR routing_json IS NULL"
        ).fetchall()
        for r in rows:
            ext = extract_all(
                subject=r["subject"],
                body=r["body"],
                received_at=r["received_at"],
                sender_name=r["sender_name"],
            )
            rt = get_routing_decision(
                category=r["category"],
                priority=r["priority"],
                text=f"{r['subject']} {r['body']}",
                actions=ext["actions"],
            )
            cur.execute(
                "UPDATE emails SET extracted_json = ?, routing_json = ? WHERE id = ?",
                (json.dumps(ext), json.dumps(rt), r["id"]),
            )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    ensure_default_demo_user()
    sync_categories_from_yaml()
    seed_database(force_reset=False)
    _backfill_structured_fields()
    with get_db() as conn:
        link_cnt = conn.execute("SELECT COUNT(*) FROM email_links").fetchone()[0]
    if link_cnt == 0:
        rebuild_inbox_links_table()
    yield


app = FastAPI(
    title="PulseMail AI - Email Intelligence & Workflow Orchestration",
    version="1.0.0",
    lifespan=lifespan,
)

ALLOWED_ORIGINS = [
    "https://kaizel-1.github.io",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:5500",
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
def serve_frontend():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "PulseMail AI API is running. Frontend index.html not found."}


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "PulseMail AI"}


@app.get("/api/dashboard")
def get_dashboard(current_user: dict = Depends(get_current_user_optional)):
    uid = current_user["id"] if isinstance(current_user, dict) else 1
    with get_db() as conn:
        cur = conn.cursor()
        total_emails = cur.execute("SELECT COUNT(*) FROM emails WHERE user_id = ?", (uid,)).fetchone()[0]
        unread_emails = cur.execute("SELECT COUNT(*) FROM emails WHERE user_id = ? AND is_read = 0", (uid,)).fetchone()[0]
        starred_emails = cur.execute("SELECT COUNT(*) FROM emails WHERE user_id = ? AND is_starred = 1", (uid,)).fetchone()[0]

        priority_rows = cur.execute(
            "SELECT priority, COUNT(*) as cnt FROM emails WHERE user_id = ? GROUP BY priority", (uid,)
        ).fetchall()
        priority_counts = {"Critical": 0, "High": 0, "Normal": 0, "Low": 0}
        for r in priority_rows:
            priority_counts[r["priority"]] = r["cnt"]

        category_rows = cur.execute(
            "SELECT category, COUNT(*) as cnt FROM emails WHERE user_id = ? GROUP BY category ORDER BY cnt DESC", (uid,)
        ).fetchall()
        category_counts = [{"category": r["category"], "count": r["cnt"]} for r in category_rows]

        pending_tasks = cur.execute("SELECT COUNT(*) FROM tasks WHERE user_id = ? AND status = 'Pending'", (uid,)).fetchone()[0]
        completed_tasks = cur.execute("SELECT COUNT(*) FROM tasks WHERE user_id = ? AND status = 'Completed'", (uid,)).fetchone()[0]
        pending_actions = cur.execute("SELECT COUNT(*) FROM suggested_actions WHERE user_id = ? AND status = 'Pending'", (uid,)).fetchone()[0]

        upcoming_deadlines_rows = cur.execute(
            """
            SELECT t.id, t.title, t.deadline, t.priority, t.status, t.reminder_suggested, e.sender_name, e.id as email_id
            FROM tasks t
            LEFT JOIN emails e ON t.email_id = e.id
            WHERE t.user_id = ? AND t.status = 'Pending' AND t.deadline IS NOT NULL AND t.deadline != ''
            ORDER BY CASE t.priority WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Normal' THEN 3 ELSE 4 END, t.id ASC
            LIMIT 8
            """,
            (uid,),
        ).fetchall()
        upcoming_deadlines = [dict(r) for r in upcoming_deadlines_rows]

        critical_recent_rows = cur.execute(
            """
            SELECT * FROM emails
            WHERE user_id = ? AND priority IN ('Critical', 'High')
            ORDER BY CASE priority WHEN 'Critical' THEN 1 ELSE 2 END, received_at DESC
            LIMIT 6
            """,
            (uid,),
        ).fetchall()
        critical_recent = [_row_to_email(r) for r in critical_recent_rows]

        return {
            "total_emails": total_emails,
            "unread_emails": unread_emails,
            "starred_emails": starred_emails,
            "critical_emails": priority_counts["Critical"],
            "high_emails": priority_counts["High"],
            "normal_emails": priority_counts["Normal"],
            "low_emails": priority_counts["Low"],
            "pending_tasks": pending_tasks,
            "completed_tasks": completed_tasks,
            "pending_actions": pending_actions,
            "upcoming_deadlines_count": len(upcoming_deadlines),
            "priority_distribution": [
                {"priority": k, "count": priority_counts[k]}
                for k in ["Critical", "High", "Normal", "Low"]
            ],
            "category_distribution": category_counts,
            "upcoming_deadlines": upcoming_deadlines,
            "recent_priority_emails": critical_recent,
        }


@app.get("/api/emails")
def list_emails(
    search: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    sort: str = Query(default="newest"),
    starred: Optional[bool] = Query(default=None),
    unread_only: Optional[bool] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    conditions = []
    params = []

    if search and search.strip():
        tokens = [t for t in search.strip().split() if t]
        for tok in tokens:
            q = f"%{tok}%"
            conditions.append(
                "(subject LIKE ? OR body LIKE ? OR sender_name LIKE ? OR sender_email LIKE ? OR category LIKE ? OR priority LIKE ? OR keywords LIKE ?)"
            )
            params.extend([q, q, q, q, q, q, q])
    if priority and priority != "All":
        conditions.append("priority = ?")
        params.append(priority)
    if category and category != "All":
        conditions.append("category = ?")
        params.append(category)
    if starred is True:
        conditions.append("is_starred = 1")
    if unread_only is True:
        conditions.append("is_read = 0")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    order_map = {
        "newest": "received_at DESC, id DESC",
        "oldest": "received_at ASC, id ASC",
        "urgency_desc": "urgency_score DESC, received_at DESC",
        "priority": "CASE priority WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Normal' THEN 3 ELSE 4 END, received_at DESC",
    }
    order_by = order_map.get(sort, "received_at DESC")

    with get_db() as conn:
        cur = conn.cursor()
        total = cur.execute(f"SELECT COUNT(*) FROM emails {where_clause}", params).fetchone()[0]
        rows = cur.execute(
            f"SELECT * FROM emails {where_clause} ORDER BY {order_by} LIMIT ? OFFSET ?",
            params + [limit, offset],
        ).fetchall()
        return {
            "total": total,
            "emails": [_row_to_email(r) for r in rows],
        }


@app.get("/api/emails/{email_id}")
def get_email_detail(email_id: int):
    with get_db() as conn:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM emails WHERE id = ?", (email_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Email not found")
        email_obj = _row_to_email(row)
        tasks = [dict(r) for r in cur.execute("SELECT * FROM tasks WHERE email_id = ? ORDER BY id DESC", (email_id,)).fetchall()]
        actions = [dict(r) for r in cur.execute("SELECT * FROM suggested_actions WHERE email_id = ? ORDER BY id DESC", (email_id,)).fetchall()]
        email_obj["tasks"] = tasks
        email_obj["suggested_actions"] = actions
        return email_obj


@app.patch("/api/emails/{email_id}")
def update_email_flags(email_id: int, payload: EmailUpdateRequest):
    with get_db() as conn:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM emails WHERE id = ?", (email_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Email not found")
        updates = []
        params = []
        if payload.is_read is not None:
            updates.append("is_read = ?")
            params.append(1 if payload.is_read else 0)
        if payload.is_starred is not None:
            updates.append("is_starred = ?")
            params.append(1 if payload.is_starred else 0)
        if updates:
            params.append(email_id)
            cur.execute(f"UPDATE emails SET {', '.join(updates)} WHERE id = ?", params)
        updated = cur.execute("SELECT * FROM emails WHERE id = ?", (email_id,)).fetchone()
        return _row_to_email(updated)


@app.patch("/api/emails/{email_id}/priority")
def override_email_priority(email_id: int, payload: PriorityUpdateRequest):
    with get_db() as conn:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM emails WHERE id = ?", (email_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Email not found")

        old_priority = row["priority"]
        cur.execute(
            "UPDATE emails SET priority = ?, priority_overridden = 1 WHERE id = ?",
            (payload.priority, email_id),
        )
        cur.execute(
            "INSERT INTO activity_logs (event_type, description, email_id, created_at) VALUES (?, ?, ?, ?)",
            (
                "PRIORITY_OVERRIDE",
                f"Manually changed priority for '{row['subject'][:55]}' from {old_priority} to {payload.priority}.",
                email_id,
                _now_str(),
            ),
        )
        updated = cur.execute("SELECT * FROM emails WHERE id = ?", (email_id,)).fetchone()
        return _row_to_email(updated)


@app.post("/api/analyze", response_model=EmailAnalyzeResponse)
def analyze_email(payload: EmailAnalyzeRequest):
    with get_db() as conn:
        cur = conn.cursor()
        settings_row = cur.execute("SELECT ai_sensitivity FROM settings WHERE id = 1").fetchone()
        sensitivity = settings_row["ai_sensitivity"] if settings_row else "Balanced"

        result = engine.analyze(
            subject=payload.subject,
            body=payload.body,
            sender_name=payload.sender_name or "External Sender",
            sender_email=payload.sender_email or "sender@example.com",
            sensitivity=sensitivity,
        )

        saved_id = None
        now = _now_str()
        if payload.save_to_inbox:
            cur.execute(
                """
                INSERT INTO emails (
                    sender_name, sender_email, subject, body, received_at,
                    category, priority, original_priority, urgency_score,
                    keywords, deadlines, action_items, recommended_action,
                    explanation, suggested_reply, is_read, is_starred, priority_overridden
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0)
                """,
                (
                    payload.sender_name or "External Sender",
                    payload.sender_email or "sender@example.com",
                    payload.subject,
                    payload.body,
                    now,
                    result["category"],
                    result["priority"],
                    result["priority"],
                    result["urgency_score"],
                    json.dumps(result["keywords"]),
                    json.dumps(result["deadlines"]),
                    json.dumps(result["action_items"]),
                    result["recommended_next_action"],
                    result["explanation"],
                    result["suggested_reply"],
                ),
            )
            saved_id = cur.lastrowid

            if result["action_items"] or result["deadlines"]:
                task_title = result["action_items"][0] if result["action_items"] else f"Review: {payload.subject[:60]}"
                dl = result["deadlines"][0] if result["deadlines"] else "This Week"
                cur.execute(
                    """
                    INSERT INTO tasks (email_id, title, deadline, priority, status, reminder_suggested, created_at)
                    VALUES (?, ?, ?, ?, 'Pending', ?, ?)
                    """,
                    (saved_id, task_title[:140], dl, result["priority"], f"Remind before {dl}", now),
                )

            if result["priority"] in ("Critical", "High"):
                cur.execute(
                    """
                    INSERT INTO suggested_actions (email_id, action_type, title, description, draft_content, status, created_at)
                    VALUES (?, 'Send Reply', ?, ?, ?, 'Pending', ?)
                    """,
                    (saved_id, f"Send Reply: {payload.subject[:50]}", result["recommended_next_action"], result["suggested_reply"], now),
                )
                cur.execute(
                    """
                    INSERT INTO notifications (title, message, level, is_read, email_id, created_at)
                    VALUES (?, ?, ?, 0, ?, ?)
                    """,
                    (f"{result['priority']} Email Analyzed", payload.subject[:100], "critical" if result["priority"] == "Critical" else "warning", saved_id, now),
                )

        cur.execute(
            "INSERT INTO activity_logs (event_type, description, email_id, created_at) VALUES (?, ?, ?, ?)",
            (
                "EMAIL_ANALYZED",
                f"Analyzed email '{payload.subject[:55]}' -> {result['category']} / {result['priority']} ({result['urgency_score']}/100).",
                saved_id,
                now,
            ),
        )

        return EmailAnalyzeResponse(**result, saved_email_id=saved_id)


@app.get("/api/tasks")
def list_tasks(status: Optional[str] = Query(default=None)):
    with get_db() as conn:
        cur = conn.cursor()
        where = ""
        params = []
        if status and status != "All":
            where = "WHERE t.status = ?"
            params.append(status)
        rows = cur.execute(
            f"""
            SELECT t.*, e.subject as email_subject, e.sender_name, e.category as email_category
            FROM tasks t
            LEFT JOIN emails e ON t.email_id = e.id
            {where}
            ORDER BY CASE t.status WHEN 'Pending' THEN 1 ELSE 2 END,
                     CASE t.priority WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Normal' THEN 3 ELSE 4 END,
                     t.id DESC
            """,
            params,
        ).fetchall()
        return {"tasks": [dict(r) for r in rows]}


@app.post("/api/tasks")
def create_task(payload: TaskCreateRequest):
    now = _now_str()
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO tasks (email_id, title, deadline, priority, status, reminder_suggested, created_at)
            VALUES (?, ?, ?, ?, 'Pending', ?, ?)
            """,
            (
                payload.email_id,
                payload.title,
                payload.deadline or "No deadline",
                payload.priority,
                f"Remind before {payload.deadline}" if payload.deadline else "Manual task",
                now,
            ),
        )
        task_id = cur.lastrowid
        cur.execute(
            "INSERT INTO activity_logs (event_type, description, email_id, created_at) VALUES (?, ?, ?, ?)",
            ("TASK_CREATED", f"Created task: {payload.title[:65]}", payload.email_id, now),
        )
        row = cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row)


@app.patch("/api/tasks/{task_id}")
def update_task_status(task_id: int, payload: TaskUpdateRequest):
    now = _now_str()
    with get_db() as conn:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Task not found")
        completed_at = now if payload.status == "Completed" else None
        cur.execute(
            "UPDATE tasks SET status = ?, completed_at = ? WHERE id = ?",
            (payload.status, completed_at, task_id),
        )
        cur.execute(
            "INSERT INTO activity_logs (event_type, description, email_id, created_at) VALUES (?, ?, ?, ?)",
            ("TASK_UPDATED", f"Marked task '{row['title'][:55]}' as {payload.status}.", row["email_id"], now),
        )
        updated = cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(updated)


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int):
    with get_db() as conn:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Task not found")
        cur.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return {"deleted": True, "id": task_id}


@app.get("/api/actions")
def list_suggested_actions(status: Optional[str] = Query(default=None)):
    with get_db() as conn:
        cur = conn.cursor()
        where = ""
        params = []
        if status and status != "All":
            where = "WHERE a.status = ?"
            params.append(status)
        rows = cur.execute(
            f"""
            SELECT a.*, e.sender_name, e.sender_email, e.subject as email_subject, e.priority as email_priority, e.category as email_category
            FROM suggested_actions a
            JOIN emails e ON a.email_id = e.id
            {where}
            ORDER BY CASE a.status WHEN 'Pending' THEN 1 ELSE 2 END, a.id DESC
            """,
            params,
        ).fetchall()
        return {"actions": [dict(r) for r in rows]}


@app.post("/api/actions/{action_id}/decide")
def decide_suggested_action(action_id: int, payload: ActionDecisionRequest):
    now = _now_str()
    with get_db() as conn:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM suggested_actions WHERE id = ?", (action_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Suggested action not found")

        draft = payload.edited_content if payload.edited_content is not None else row["draft_content"]
        cur.execute(
            "UPDATE suggested_actions SET status = ?, draft_content = ?, decided_at = ? WHERE id = ?",
            (payload.decision, draft, now, action_id),
        )
        cur.execute(
            "INSERT INTO activity_logs (event_type, description, email_id, created_at) VALUES (?, ?, ?, ?)",
            (
                f"ACTION_{payload.decision.upper()}",
                f"{payload.decision} suggested action '{row['title'][:55]}'.",
                row["email_id"],
                now,
            ),
        )
        if payload.decision == "Approved":
            cur.execute(
                "INSERT INTO notifications (title, message, level, is_read, email_id, created_at) VALUES (?, ?, 'success', 0, ?, ?)",
                ("Workflow Action Approved", f"Approved: {row['title'][:80]}", row["email_id"], now),
            )
        updated = cur.execute("SELECT * FROM suggested_actions WHERE id = ?", (action_id,)).fetchone()
        return dict(updated)


@app.get("/api/notifications")
def list_notifications():
    with get_db() as conn:
        cur = conn.cursor()
        rows = cur.execute("SELECT * FROM notifications ORDER BY is_read ASC, id DESC LIMIT 25").fetchall()
        unread = cur.execute("SELECT COUNT(*) FROM notifications WHERE is_read = 0").fetchone()[0]
        return {"unread_count": unread, "notifications": [dict(r) for r in rows]}


@app.post("/api/notifications/mark-all-read")
def mark_all_notifications_read():
    with get_db() as conn:
        conn.execute("UPDATE notifications SET is_read = 1")
        return {"ok": True}


@app.patch("/api/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int):
    with get_db() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notif_id,))
        return {"ok": True}


@app.get("/api/activity")
def get_activity_history(limit: int = Query(default=60, ge=1, le=200)):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return {"activities": [dict(r) for r in rows]}


@app.get("/api/analytics")
def get_analytics():
    with get_db() as conn:
        cur = conn.cursor()
        matrix_rows = cur.execute(
            """
            SELECT category, priority, COUNT(*) as cnt
            FROM emails
            GROUP BY category, priority
            """
        ).fetchall()

        avg_urgency_rows = cur.execute(
            "SELECT category, ROUND(AVG(urgency_score), 1) as avg_urgency, COUNT(*) as total FROM emails GROUP BY category ORDER BY avg_urgency DESC"
        ).fetchall()

        overridden_count = cur.execute("SELECT COUNT(*) FROM emails WHERE priority_overridden = 1").fetchone()[0]
        total_emails = cur.execute("SELECT COUNT(*) FROM emails").fetchone()[0]

        task_stats = cur.execute(
            "SELECT status, COUNT(*) as cnt FROM tasks GROUP BY status"
        ).fetchall()
        action_stats = cur.execute(
            "SELECT status, COUNT(*) as cnt FROM suggested_actions GROUP BY status"
        ).fetchall()

        return {
            "category_priority_matrix": [dict(r) for r in matrix_rows],
            "category_urgency": [dict(r) for r in avg_urgency_rows],
            "override_count": overridden_count,
            "total_emails": total_emails,
            "ai_acceptance_rate": round(((total_emails - overridden_count) / max(total_emails, 1)) * 100, 1),
            "task_stats": {r["status"]: r["cnt"] for r in task_stats},
            "action_stats": {r["status"]: r["cnt"] for r in action_stats},
        }


@app.get("/api/settings")
def get_settings():
    with get_db() as conn:
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        d = dict(row)
        d["dark_mode"] = bool(d["dark_mode"])
        d["auto_extract_tasks"] = bool(d["auto_extract_tasks"])
        d["deadline_reminders"] = bool(d["deadline_reminders"])
        d["critical_alerts"] = bool(d["critical_alerts"])
        return d


@app.patch("/api/settings")
def update_settings(payload: SettingsUpdateRequest):
    with get_db() as conn:
        cur = conn.cursor()
        updates = []
        params = []
        data = payload.model_dump(exclude_none=True)
        for k, v in data.items():
            updates.append(f"{k} = ?")
            if isinstance(v, bool):
                params.append(1 if v else 0)
            else:
                params.append(v)
        if updates:
            cur.execute(f"UPDATE settings SET {', '.join(updates)} WHERE id = 1", params)
            cur.execute(
                "INSERT INTO activity_logs (event_type, description, email_id, created_at) VALUES (?, ?, NULL, ?)",
                ("SETTINGS_UPDATED", f"Updated preferences: {', '.join(data.keys())}.", _now_str()),
            )
        row = cur.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        d = dict(row)
        d["dark_mode"] = bool(d["dark_mode"])
        d["auto_extract_tasks"] = bool(d["auto_extract_tasks"])
        d["deadline_reminders"] = bool(d["deadline_reminders"])
        d["critical_alerts"] = bool(d["critical_alerts"])
        return d


@app.post("/api/demo/reset")
def reset_demo_data():
    seed_database(force_reset=True)
    rebuild_inbox_links_table()
    return {"status": "reset_complete"}


@app.get("/api/categories")
def api_get_categories():
    return {"categories": get_runtime_categories(enabled_only=False)}


@app.put("/api/categories")
def api_put_categories(payload: dict = Body(...)):
    cats = payload.get("categories")
    if not isinstance(cats, list):
        raise HTTPException(status_code=422, detail="'categories' must be a list.")
    try:
        updated = update_runtime_categories(cats)
        return {"categories": updated}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/emails/{email_id}/review")
def get_email_review(email_id: int):
    with get_db() as conn:
        cur = conn.cursor()
        row = cur.execute("SELECT * FROM emails WHERE id = ?", (email_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Email not found")
        email_obj = _row_to_email(row)

        settings_row = cur.execute("SELECT ai_sensitivity FROM settings WHERE id = 1").fetchone()
        sensitivity = settings_row["ai_sensitivity"] if settings_row else "Balanced"

        analysis = engine.analyze(
            subject=email_obj["subject"],
            body=email_obj["body"],
            sender_name=email_obj["sender_name"],
            sender_email=email_obj["sender_email"],
            sensitivity=sensitivity,
            received_at=email_obj["received_at"],
        )

        link_rows = cur.execute(
            """
            SELECT l.target_email_id as id, l.reason, l.score,
                   e.subject, e.sender_name, e.sender_email, e.received_at, e.priority, e.category
            FROM email_links l
            JOIN emails e ON l.target_email_id = e.id
            WHERE l.source_email_id = ?
            ORDER BY l.score DESC, e.received_at DESC
            LIMIT 20
            """,
            (email_id,),
        ).fetchall()
        related_emails = []
        for r in link_rows:
            d = dict(r)
            d["similarity_score"] = d["score"]
            d["is_potential_duplicate"] = d["reason"] in ("same_normalized_subject", "tfidf_near_duplicate") or float(d["score"]) >= 0.85
            related_emails.append(d)

        return {
            "email": email_obj,
            "category": analysis["category"],
            "confidence": analysis["confidence"],
            "category_reason": analysis["category_reason"],
            "priority": analysis["priority"],
            "urgency_score": analysis["urgency_score"],
            "urgency_breakdown": analysis["urgency_breakdown"],
            "factors_increasing": analysis["factors_increasing"],
            "factors_reducing": analysis["factors_reducing"],
            "explanation": analysis["explanation"],
            "extraction": analysis["extraction"],
            "routing": analysis["routing"],
            "next_steps": analysis["next_steps"],
            "related_emails": related_emails,
            "model_used": analysis["model_used"],
        }


@app.get("/api/emails/{email_id}/related")
def get_related_emails(email_id: int):
    with get_db() as conn:
        cur = conn.cursor()
        exists = cur.execute("SELECT id, subject FROM emails WHERE id = ?", (email_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Email not found")
        link_rows = cur.execute(
            """
            SELECT l.target_email_id as id, l.reason, l.score as similarity_score,
                   e.subject, e.sender_name, e.sender_email, e.received_at, e.priority, e.category
            FROM email_links l
            JOIN emails e ON l.target_email_id = e.id
            WHERE l.source_email_id = ?
            ORDER BY l.score DESC, e.received_at DESC
            LIMIT 25
            """,
            (email_id,),
        ).fetchall()
        related = []
        duplicates = []
        for r in link_rows:
            d = dict(r)
            d["is_potential_duplicate"] = d["reason"] in ("same_normalized_subject", "tfidf_near_duplicate") or float(d["similarity_score"]) >= 0.85
            related.append(d)
            if d["is_potential_duplicate"]:
                duplicates.append(d)
        return {
            "email_id": email_id,
            "total_related": len(related),
            "related_emails": related,
            "duplicate_requests": duplicates,
        }


@app.get("/api/evaluation/latest")
def get_latest_evaluation():
    if not REPORTS_JSON.exists():
        raise HTTPException(status_code=404, detail="Evaluation report not generated yet. Run python -m backend.evaluation.run")
    with REPORTS_JSON.open("r", encoding="utf-8") as f:
        return json.load(f)


# ---- JWT Auth & Multi-User Endpoints ----
@app.post("/api/auth/register")
def register_user(payload: UserRegisterRequest):
    email_norm = payload.email.strip().lower()
    now = _now_str()
    with get_db() as conn:
        cur = conn.cursor()
        exists = cur.execute("SELECT id FROM users WHERE lower(email) = ?", (email_norm,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="Email is already registered.")
        cur.execute(
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (payload.name.strip(), email_norm, hash_password(payload.password), payload.role or "User", now),
        )
        uid = cur.lastrowid
        user_row = dict(cur.execute("SELECT id, name, email, role, created_at FROM users WHERE id = ?", (uid,)).fetchone())
    token = create_access_token(uid, email_norm)
    return {"access_token": token, "token_type": "bearer", "user": user_row}


@app.post("/api/auth/login")
def login_user(payload: UserLoginRequest):
    email_norm = payload.email.strip().lower()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (email_norm,)).fetchone()
    if not row or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(row["id"], row["email"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": row["id"], "name": row["name"], "email": row["email"], "role": row["role"]},
    }


@app.get("/api/auth/me")
def get_me(current_user: dict = Depends(get_current_user_required)):
    return {"user": current_user}


# ---- IMAP/SMTP Integration & Human-Approved Send ----
@app.post("/api/integrations/imap/connect")
def api_imap_connect(payload: ImapConnectRequest, current_user: dict = Depends(get_current_user_optional)):
    uid = current_user["id"] if isinstance(current_user, dict) else 1
    try:
        acc = connect_imap_account(
            user_id=uid,
            email_address=payload.email_address,
            imap_host=payload.imap_host,
            imap_port=payload.imap_port,
            smtp_host=payload.smtp_host,
            smtp_port=payload.smtp_port,
            username=payload.username,
            password=payload.password,
            use_ssl=payload.use_ssl,
            verify_connection=payload.verify_connection,
        )
        return {"account": acc}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"IMAP/SMTP connection failed: {exc}")


@app.get("/api/integrations/imap/accounts")
def api_imap_accounts(current_user: dict = Depends(get_current_user_optional)):
    uid = current_user["id"] if isinstance(current_user, dict) else 1
    return {"accounts": list_imap_accounts(uid)}


@app.post("/api/integrations/imap/sync")
def api_imap_sync(payload: ImapSyncRequest = Body(default=ImapSyncRequest()), current_user: dict = Depends(get_current_user_optional)):
    uid = current_user["id"] if isinstance(current_user, dict) else 1
    try:
        return sync_imap_emails(user_id=uid, account_id=payload.account_id, limit=payload.limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"IMAP sync failed: {exc}")


@app.post("/api/actions/{action_id}/send")
def api_send_approved_action(
    action_id: int,
    payload: ActionSendRequest = Body(default=ActionSendRequest()),
    current_user: dict = Depends(get_current_user_optional),
):
    uid = current_user["id"] if isinstance(current_user, dict) else 1
    with get_db() as conn:
        cur = conn.cursor()
        row = cur.execute(
            """
            SELECT a.*, e.sender_email, e.subject
            FROM suggested_actions a
            JOIN emails e ON a.email_id = e.id
            WHERE a.id = ?
            """,
            (action_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Suggested action not found")
        if row["status"] != "Approved":
            raise HTTPException(
                status_code=400,
                detail=f"Human approval required before sending. Current status is '{row['status']}'.",
            )

    to_email = row["sender_email"]
    subject = f"Re: {row['subject']}"
    body = row["draft_content"] or ""
    provider = payload.provider or "auto"

    try:
        if provider == "gmail":
            res = send_via_gmail(uid, to_email, subject, body)
        elif provider == "smtp":
            res = send_via_smtp(uid, to_email, subject, body, account_id=payload.account_id)
        else:
            # Auto: try Gmail OAuth first, then SMTP
            try:
                res = send_via_gmail(uid, to_email, subject, body)
            except ValueError:
                res = send_via_smtp(uid, to_email, subject, body, account_id=payload.account_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to send email: {exc}")

    now = _now_str()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO activity_logs (user_id, event_type, description, email_id, created_at) VALUES (?, 'EMAIL_SENT', ?, ?, ?)",
            (uid, f"Sent approved reply to {to_email} via {res['provider']}.", row["email_id"], now),
        )
    return res


# ---- Gmail OAuth 2.0 Endpoints ----
@app.get("/api/integrations/gmail/status")
def api_gmail_status(current_user: dict = Depends(get_current_user_optional)):
    uid = current_user["id"] if isinstance(current_user, dict) else 1
    return get_gmail_status(uid)


@app.get("/api/integrations/gmail/auth-url")
def api_gmail_auth_url(current_user: dict = Depends(get_current_user_optional)):
    uid = current_user["id"] if isinstance(current_user, dict) else 1
    email = current_user.get("email", "aarav.sharma@campus.edu") if isinstance(current_user, dict) else "aarav.sharma@campus.edu"
    try:
        return {"auth_url": build_gmail_auth_url(uid, email)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/integrations/gmail/callback")
def api_gmail_callback(code: str = Query(...), state: str = Query(...)):
    try:
        return handle_gmail_callback(code, state)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Gmail OAuth callback failed: {exc}")


@app.post("/api/integrations/gmail/sync")
def api_gmail_sync(limit: int = Query(default=10, ge=1, le=50), current_user: dict = Depends(get_current_user_optional)):
    uid = current_user["id"] if isinstance(current_user, dict) else 1
    try:
        return sync_gmail_emails(uid, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gmail sync failed: {exc}")


@app.get("/review/{email_id}")
def serve_review_spa(email_id: int):
    return serve_frontend()


@app.get("/evaluation")
def serve_evaluation_spa():
    return serve_frontend()

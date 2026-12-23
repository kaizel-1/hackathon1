import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "email_intelligence.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS emails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_name TEXT NOT NULL,
                sender_email TEXT NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                received_at TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                original_priority TEXT NOT NULL,
                urgency_score INTEGER NOT NULL,
                keywords TEXT NOT NULL,
                deadlines TEXT NOT NULL,
                action_items TEXT NOT NULL,
                recommended_action TEXT NOT NULL,
                explanation TEXT NOT NULL,
                suggested_reply TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                is_starred INTEGER NOT NULL DEFAULT 0,
                priority_overridden INTEGER NOT NULL DEFAULT 0
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email_id INTEGER,
                title TEXT NOT NULL,
                deadline TEXT,
                priority TEXT NOT NULL DEFAULT 'Normal',
                status TEXT NOT NULL DEFAULT 'Pending',
                reminder_suggested TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY (email_id) REFERENCES emails (id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS suggested_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email_id INTEGER NOT NULL,
                action_type TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                draft_content TEXT,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL,
                decided_at TEXT,
                FOREIGN KEY (email_id) REFERENCES emails (id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                description TEXT NOT NULL,
                email_id INTEGER,
                created_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                level TEXT NOT NULL DEFAULT 'info',
                is_read INTEGER NOT NULL DEFAULT 0,
                email_id INTEGER,
                created_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                dark_mode INTEGER NOT NULL DEFAULT 0,
                user_name TEXT NOT NULL DEFAULT 'Aarav Sharma',
                user_email TEXT NOT NULL DEFAULT 'aarav.sharma@campus.edu',
                user_role TEXT NOT NULL DEFAULT 'Computer Science Senior & Hackathon Lead',
                ai_sensitivity TEXT NOT NULL DEFAULT 'Balanced',
                auto_extract_tasks INTEGER NOT NULL DEFAULT 1,
                deadline_reminders INTEGER NOT NULL DEFAULT 1,
                critical_alerts INTEGER NOT NULL DEFAULT 1
            )
        """)

        cursor.execute("""
            INSERT OR IGNORE INTO settings (id, dark_mode, user_name, user_email, user_role)
            VALUES (1, 0, 'Aarav Sharma', 'aarav.sharma@campus.edu', 'Computer Science Senior & Hackathon Lead')
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                name TEXT PRIMARY KEY,
                description TEXT NOT NULL DEFAULT '',
                keywords TEXT NOT NULL DEFAULT '[]',
                example_phrases TEXT NOT NULL DEFAULT '[]',
                default_department TEXT NOT NULL DEFAULT 'General',
                default_priority TEXT NOT NULL DEFAULT 'Normal',
                enabled INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS email_links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_email_id INTEGER NOT NULL,
                target_email_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                score REAL NOT NULL DEFAULT 1.0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (source_email_id) REFERENCES emails (id) ON DELETE CASCADE,
                FOREIGN KEY (target_email_id) REFERENCES emails (id) ON DELETE CASCADE
            )
        """)

        # Additive columns on emails for structured extraction & routing persistence
        existing_cols = {
            row["name"] for row in cursor.execute("PRAGMA table_info(emails)").fetchall()
        }
        if "extracted_json" not in existing_cols:
            cursor.execute("ALTER TABLE emails ADD COLUMN extracted_json TEXT DEFAULT NULL")
        if "routing_json" not in existing_cols:
            cursor.execute("ALTER TABLE emails ADD COLUMN routing_json TEXT DEFAULT NULL")

        # Multi-user auth & external integration tables (additive)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'User',
                created_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS oauth_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                provider TEXT NOT NULL DEFAULT 'gmail',
                email_address TEXT NOT NULL,
                access_token TEXT NOT NULL,
                refresh_token TEXT,
                token_expiry TEXT,
                scopes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS email_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                provider TEXT NOT NULL DEFAULT 'imap_smtp',
                email_address TEXT NOT NULL,
                imap_host TEXT NOT NULL,
                imap_port INTEGER NOT NULL DEFAULT 993,
                smtp_host TEXT NOT NULL,
                smtp_port INTEGER NOT NULL DEFAULT 465,
                username TEXT NOT NULL,
                encrypted_password TEXT NOT NULL,
                use_ssl INTEGER NOT NULL DEFAULT 1,
                last_synced_at TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)

        for tbl in ("emails", "tasks", "suggested_actions", "activity_logs", "notifications"):
            tcols = {row["name"] for row in cursor.execute(f"PRAGMA table_info({tbl})").fetchall()}
            if "user_id" not in tcols:
                cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN user_id INTEGER NOT NULL DEFAULT 1")

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import yaml

from .database import get_db

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
CATEGORIES_YAML = CONFIG_DIR / "categories.yaml"
SENDERS_YAML = CONFIG_DIR / "senders.yaml"
ROUTING_YAML = CONFIG_DIR / "routing.yaml"


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_categories_yaml() -> List[Dict]:
    if not CATEGORIES_YAML.exists():
        return []
    with CATEGORIES_YAML.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("categories", [])


def save_categories_yaml(categories: List[Dict]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    serializable = []
    for c in categories:
        serializable.append({
            "name": c["name"],
            "description": c.get("description", ""),
            "keywords": list(c.get("keywords", [])),
            "example_phrases": list(c.get("example_phrases", [])),
            "default_department": c.get("default_department", "General"),
            "default_priority": c.get("default_priority", "Normal"),
            "enabled": bool(c.get("enabled", True)),
        })
    with CATEGORIES_YAML.open("w", encoding="utf-8") as f:
        yaml.safe_dump({"categories": serializable}, f, sort_keys=False, allow_unicode=True)


def sync_categories_from_yaml() -> List[Dict]:
    yaml_cats = load_categories_yaml()
    now = _now_str()
    with get_db() as conn:
        cur = conn.cursor()
        for c in yaml_cats:
            cur.execute(
                """
                INSERT INTO categories (
                    name, description, keywords, example_phrases,
                    default_department, default_priority, enabled, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    description = excluded.description,
                    keywords = excluded.keywords,
                    example_phrases = excluded.example_phrases,
                    default_department = excluded.default_department,
                    default_priority = excluded.default_priority,
                    enabled = excluded.enabled,
                    updated_at = excluded.updated_at
                """,
                (
                    c["name"],
                    c.get("description", ""),
                    json.dumps(c.get("keywords", [])),
                    json.dumps(c.get("example_phrases", [])),
                    c.get("default_department", "General"),
                    c.get("default_priority", "Normal"),
                    1 if c.get("enabled", True) else 0,
                    now,
                ),
            )
    return get_runtime_categories()


def get_runtime_categories(enabled_only: bool = False) -> List[Dict]:
    with get_db() as conn:
        cur = conn.cursor()
        sql = "SELECT * FROM categories"
        if enabled_only:
            sql += " WHERE enabled = 1"
        sql += " ORDER BY rowid ASC"
        rows = cur.execute(sql).fetchall()
        result = []
        for r in rows:
            result.append({
                "name": r["name"],
                "description": r["description"],
                "keywords": json.loads(r["keywords"]) if r["keywords"] else [],
                "example_phrases": json.loads(r["example_phrases"]) if r["example_phrases"] else [],
                "default_department": r["default_department"],
                "default_priority": r["default_priority"],
                "enabled": bool(r["enabled"]),
                "updated_at": r["updated_at"],
            })
        return result


def update_runtime_categories(categories: List[Dict]) -> List[Dict]:
    seen = set()
    enabled_count = 0
    for c in categories:
        name = (c.get("name") or "").strip()
        if not name:
            raise ValueError("Category name cannot be empty.")
        key = name.lower()
        if key in seen:
            raise ValueError(f"Duplicate category name: {name}")
        seen.add(key)
        if c.get("enabled", True):
            enabled_count += 1
    if enabled_count < 2:
        raise ValueError("At least two categories must be enabled.")

    now = _now_str()
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM categories")
        for c in categories:
            cur.execute(
                """
                INSERT INTO categories (
                    name, description, keywords, example_phrases,
                    default_department, default_priority, enabled, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    c["name"].strip(),
                    c.get("description", ""),
                    json.dumps(c.get("keywords", [])),
                    json.dumps(c.get("example_phrases", [])),
                    c.get("default_department", "General"),
                    c.get("default_priority", "Normal"),
                    1 if c.get("enabled", True) else 0,
                    now,
                ),
            )
    save_categories_yaml(categories)
    return get_runtime_categories()


def load_vip_senders() -> List[Dict]:
    if not SENDERS_YAML.exists():
        return []
    with SENDERS_YAML.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("vip_senders", [])


def load_routing_rules() -> Dict:
    if not ROUTING_YAML.exists():
        return {}
    with ROUTING_YAML.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("routing_rules", {})

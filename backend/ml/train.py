import json
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline

from backend.config_loader import get_runtime_categories, sync_categories_from_yaml
from backend.database import get_db, init_db
from backend.extractor import extract_dates_with_spans
from backend.urgency import compute_urgency_breakdown, strip_subject_prefixes, tune_thresholds

ROOT_DIR = Path(__file__).resolve().parents[2]
DATASET_PATH = ROOT_DIR / "data" / "labelled_emails.jsonl"
SPLITS_PATH = ROOT_DIR / "data" / "splits.json"
MODEL_PATH = Path(__file__).resolve().parent / "model.joblib"


def load_labelled_dataset() -> List[Dict]:
    records = []
    with DATASET_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def get_or_create_splits(records: List[Dict], n_splits: int = 5) -> Dict:
    if SPLITS_PATH.exists():
        with SPLITS_PATH.open("r", encoding="utf-8") as f:
            return json.load(f)

    X = [f"{strip_subject_prefixes(r['subject'])}. {r['body']}" for r in records]
    y = [r["gold_category"] for r in records]
    groups = [r["thread_id"] or r["id"] for r in records]

    sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=42)
    train_idx, test_idx = next(sgkf.split(X, y, groups))

    splits = {
        "seed": 42,
        "n_splits": n_splits,
        "train_ids": [records[i]["id"] for i in train_idx],
        "test_ids": [records[i]["id"] for i in test_idx],
    }
    SPLITS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SPLITS_PATH.open("w", encoding="utf-8") as f:
        json.dump(splits, f, indent=2)
    return splits


def train_and_save() -> Dict:
    init_db()
    sync_categories_from_yaml()
    enabled_cats = [c["name"] for c in get_runtime_categories(enabled_only=True)]
    enabled_set = set(enabled_cats)

    records = load_labelled_dataset()
    splits = get_or_create_splits(records)
    train_ids = set(splits["train_ids"])

    train_records = [
        r for r in records
        if r["id"] in train_ids and r["gold_category"] in enabled_set
    ]
    texts = [f"{strip_subject_prefixes(r['subject'])}. {r['body']}" for r in train_records]
    labels = [r["gold_category"] for r in train_records]

    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english", min_df=1)),
        ("clf", LogisticRegression(max_iter=1000, C=2.5)),
    ])
    pipeline.fit(texts, labels)

    # Tune urgency thresholds on training split only
    train_scores = []
    train_gold_prios = []
    for r in train_records:
        dates = extract_dates_with_spans(r["body"], r.get("received_at"))
        dl_texts = [d["text"] for d in dates if d["kind"] == "deadline"]
        urg = compute_urgency_breakdown(
            subject=r["subject"],
            body=r["body"],
            sender_name=r["sender_name"],
            sender_email=r["sender_email"],
            category=r["gold_category"],
            deadlines=dl_texts,
        )
        train_scores.append(urg["urgency_score"])
        train_gold_prios.append(r["gold_priority"])

    tuned_thresholds = tune_thresholds(train_scores, train_gold_prios)

    # Report how many legacy rows would change priority under tuned thresholds
    legacy_changed = 0
    legacy_total = 0
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, sender_name, sender_email, subject, body, category, priority, received_at FROM emails"
        ).fetchall()
        legacy_total = len(rows)
        for row in rows:
            dates = extract_dates_with_spans(row["body"], row["received_at"])
            dl_texts = [d["text"] for d in dates if d["kind"] == "deadline"]
            urg = compute_urgency_breakdown(
                subject=row["subject"],
                body=row["body"],
                sender_name=row["sender_name"],
                sender_email=row["sender_email"],
                category=row["category"],
                deadlines=dl_texts,
                thresholds=tuned_thresholds,
            )
            if urg["priority"] != row["priority"]:
                legacy_changed += 1

    artifact = {
        "pipeline": pipeline,
        "classes": list(pipeline.classes_),
        "enabled_categories": enabled_cats,
        "tuned_thresholds": tuned_thresholds,
        "train_count": len(train_records),
        "legacy_total": legacy_total,
        "legacy_priority_changed": legacy_changed,
    }
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, MODEL_PATH)

    print(f"Trained model on {len(train_records)} training emails across {len(enabled_cats)} enabled categories.")
    print(f"Tuned thresholds (train split only): {tuned_thresholds}")
    print(f"Legacy rows priority changes under new breakdown+thresholds: {legacy_changed}/{legacy_total}")
    return artifact


if __name__ == "__main__":
    train_and_save()

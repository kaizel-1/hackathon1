import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline

from backend.config_loader import get_runtime_categories, sync_categories_from_yaml
from backend.database import init_db
from backend.extractor import extract_dates_with_spans, extract_references
from backend.linker import link_emails
from backend.ml.train import get_or_create_splits, load_labelled_dataset, train_and_save
from backend.urgency import compute_urgency_breakdown, strip_subject_prefixes

ROOT_DIR = Path(__file__).resolve().parents[2]
REPORTS_DIR = ROOT_DIR / "reports"
EVAL_JSON_PATH = REPORTS_DIR / "evaluation.json"
EVAL_MD_PATH = REPORTS_DIR / "evaluation.md"

PRIORITY_ORDER = ["Low", "Normal", "High", "Critical"]
PRIORITY_IDX = {p: i for i, p in enumerate(PRIORITY_ORDER)}


def _keyword_baseline_category(text: str, categories: List[Dict]) -> str:
    tl = text.lower()
    best_cat = categories[0]["name"] if categories else "Work"
    best_score = -1
    for c in categories:
        if not c.get("enabled", True):
            continue
        score = sum(1 for kw in c.get("keywords", []) if str(kw).lower() in tl)
        if score > best_score:
            best_score = score
            best_cat = c["name"]
    return best_cat


def _within_one_level(y_true: List[str], y_pred: List[str]) -> float:
    if not y_true:
        return 0.0
    hits = sum(
        1 for yt, yp in zip(y_true, y_pred)
        if abs(PRIORITY_IDX[yt] - PRIORITY_IDX[yp]) <= 1
    )
    return round(hits / len(y_true), 4)


def run_evaluation() -> Dict:
    init_db()
    sync_categories_from_yaml()
    runtime_cats = get_runtime_categories(enabled_only=True)
    cat_names = [c["name"] for c in runtime_cats]

    records = load_labelled_dataset()
    splits = get_or_create_splits(records)
    artifact = train_and_save()

    pipeline: Pipeline = artifact["pipeline"]
    thresholds: Dict[str, int] = artifact["tuned_thresholds"]

    test_ids = set(splits["test_ids"])
    train_ids = set(splits["train_ids"])
    train_records = [r for r in records if r["id"] in train_ids]
    test_records = [r for r in records if r["id"] in test_ids]

    # 1. Category Evaluation on Test Split
    X_test = [f"{strip_subject_prefixes(r['subject'])}. {r['body']}" for r in test_records]
    y_cat_true = [r["gold_category"] for r in test_records]
    y_cat_pred = list(pipeline.predict(X_test))

    cat_acc = round(float(accuracy_score(y_cat_true, y_cat_pred)), 4)
    cat_macro_f1 = round(float(f1_score(y_cat_true, y_cat_pred, labels=cat_names, average="macro", zero_division=0)), 4)
    p_cls, r_cls, f1_cls, sup_cls = precision_recall_fscore_support(
        y_cat_true, y_cat_pred, labels=cat_names, zero_division=0
    )
    per_class = []
    for i, cname in enumerate(cat_names):
        per_class.append({
            "category": cname,
            "precision": round(float(p_cls[i]), 4),
            "recall": round(float(r_cls[i]), 4),
            "f1": round(float(f1_cls[i]), 4),
            "support": int(sup_cls[i]),
        })
    cat_cm = confusion_matrix(y_cat_true, y_cat_pred, labels=cat_names).tolist()

    # Baselines
    maj_cat = Counter(r["gold_category"] for r in train_records).most_common(1)[0][0]
    maj_cat_acc = round(float(accuracy_score(y_cat_true, [maj_cat] * len(y_cat_true))), 4)
    kw_cat_preds = [_keyword_baseline_category(x, runtime_cats) for x in X_test]
    kw_cat_acc = round(float(accuracy_score(y_cat_true, kw_cat_preds)), 4)
    kw_cat_f1 = round(float(f1_score(y_cat_true, kw_cat_preds, labels=cat_names, average="macro", zero_division=0)), 4)

    # 2. Priority Evaluation on Test Split
    y_prio_true = [r["gold_priority"] for r in test_records]
    y_prio_pred = []
    for r, pred_cat in zip(test_records, y_cat_pred):
        dates = extract_dates_with_spans(r["body"], r.get("received_at"))
        dl_texts = [d["text"] for d in dates if d["kind"] == "deadline"]
        urg = compute_urgency_breakdown(
            subject=r["subject"],
            body=r["body"],
            sender_name=r["sender_name"],
            sender_email=r["sender_email"],
            category=pred_cat,
            deadlines=dl_texts,
            thresholds=thresholds,
        )
        y_prio_pred.append(urg["priority"])

    prio_acc = round(float(accuracy_score(y_prio_true, y_prio_pred)), 4)
    prio_within_one = _within_one_level(y_prio_true, y_prio_pred)
    prio_macro_f1 = round(float(f1_score(y_prio_true, y_prio_pred, labels=PRIORITY_ORDER, average="macro", zero_division=0)), 4)
    prio_cm = confusion_matrix(y_prio_true, y_prio_pred, labels=PRIORITY_ORDER).tolist()

    maj_prio = Counter(r["gold_priority"] for r in train_records).most_common(1)[0][0]
    maj_prio_acc = round(float(accuracy_score(y_prio_true, [maj_prio] * len(y_prio_true))), 4)

    # 3. 5-Fold Grouped Cross-Validation
    X_all = [f"{strip_subject_prefixes(r['subject'])}. {r['body']}" for r in records]
    y_all_cat = [r["gold_category"] for r in records]
    groups_all = [r["thread_id"] or r["id"] for r in records]
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)

    cv_cat_accs, cv_cat_f1s = [], []
    cv_prio_accs, cv_prio_f1s = [], []
    for tr_idx, te_idx in sgkf.split(X_all, y_all_cat, groups_all):
        fold_pipe = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")),
            ("clf", LogisticRegression(max_iter=1000, C=2.5)),
        ])
        fold_pipe.fit([X_all[i] for i in tr_idx], [y_all_cat[i] for i in tr_idx])
        fold_preds = list(fold_pipe.predict([X_all[i] for i in te_idx]))
        fold_true = [y_all_cat[i] for i in te_idx]
        cv_cat_accs.append(accuracy_score(fold_true, fold_preds))
        cv_cat_f1s.append(f1_score(fold_true, fold_preds, labels=cat_names, average="macro", zero_division=0))

        # Priority on fold
        fp_true, fp_pred = [], []
        for idx_i, p_cat in zip(te_idx, fold_preds):
            rec = records[idx_i]
            dates = extract_dates_with_spans(rec["body"], rec.get("received_at"))
            dl_texts = [d["text"] for d in dates if d["kind"] == "deadline"]
            urg = compute_urgency_breakdown(
                subject=rec["subject"], body=rec["body"],
                sender_name=rec["sender_name"], sender_email=rec["sender_email"],
                category=p_cat, deadlines=dl_texts, thresholds=thresholds,
            )
            fp_true.append(rec["gold_priority"])
            fp_pred.append(urg["priority"])
        cv_prio_accs.append(accuracy_score(fp_true, fp_pred))
        cv_prio_f1s.append(f1_score(fp_true, fp_pred, labels=PRIORITY_ORDER, average="macro", zero_division=0))

    # 4. Top 10 Misclassifications (Category + Priority)
    misclassifications = []
    for r, tc, pc, tp, pp in zip(test_records, y_cat_true, y_cat_pred, y_prio_true, y_prio_pred):
        if tc != pc:
            misclassifications.append({
                "email_id": r["id"],
                "task": "Category",
                "true_label": tc,
                "predicted_label": pc,
                "snippet": r["subject"][:90],
            })
        if tp != pp:
            misclassifications.append({
                "email_id": r["id"],
                "task": "Priority",
                "true_label": tp,
                "predicted_label": pp,
                "snippet": r["subject"][:90],
            })
    misclassifications = misclassifications[:10]

    # 5. Thread-linking Precision & Recall against thread_id
    all_links = link_emails(records)
    gold_pairs = set()
    by_tid: Dict[str, List[str]] = {}
    for r in records:
        if r["thread_id"]:
            by_tid.setdefault(r["thread_id"], []).append(r["id"])
    for tid, ids in by_tid.items():
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                gold_pairs.add(tuple(sorted((ids[i], ids[j]))))

    pred_pairs = set()
    for src_id, targets in all_links.items():
        for t in targets:
            pred_pairs.add(tuple(sorted((src_id, str(t["target_id"])))))

    tp_link = len(gold_pairs & pred_pairs)
    link_prec = round(tp_link / max(len(pred_pairs), 1), 4)
    link_rec = round(tp_link / max(len(gold_pairs), 1), 4)

    # 6. Reference & Date Extraction Precision & Recall
    ref_tp = ref_fp = ref_fn = 0
    date_tp = date_fp = date_fn = 0
    for r in test_records:
        exp_refs = {x.lower() for x in r.get("expected_references", [])}
        got_refs = {x["text"].lower() for x in extract_references(r["body"], r["subject"])}
        ref_tp += len(exp_refs & got_refs)
        ref_fp += len(got_refs - exp_refs)
        ref_fn += len(exp_refs - got_refs)

        exp_dates = {x.lower() for x in r.get("expected_dates", [])}
        got_dates = {x["text"].lower() for x in extract_dates_with_spans(r["body"], r.get("received_at"))}
        # Allow substring match for "by EOD" vs "EOD"
        matched_exp = set()
        matched_got = set()
        for ed in exp_dates:
            for gd in got_dates:
                if ed in gd or gd in ed:
                    matched_exp.add(ed)
                    matched_got.add(gd)
        date_tp += len(matched_exp)
        date_fp += len(got_dates - matched_got)
        date_fn += len(exp_dates - matched_exp)

    ref_prec = round(ref_tp / max(ref_tp + ref_fp, 1), 4)
    ref_rec = round(ref_tp / max(ref_tp + ref_fn, 1), 4)
    date_prec = round(date_tp / max(date_tp + date_fp, 1), 4)
    date_rec = round(date_tp / max(date_tp + date_fn, 1), 4)

    report = {
        "dataset_size": len(records),
        "train_size": len(train_records),
        "test_size": len(test_records),
        "caveats": [
            "Gold labels in data/labelled_emails.jsonl were authored by the hackathon team, not independently annotated.",
            "The 325 legacy rows in email_intelligence.db are excluded from accuracy metrics to prevent duplicate-template inflation.",
            "Suggested-action acceptance rate in Analytics reflects reviewer agreement, not model accuracy.",
        ],
        "category": {
            "labels": cat_names,
            "accuracy": cat_acc,
            "macro_f1": cat_macro_f1,
            "per_class": per_class,
            "confusion_matrix": cat_cm,
            "cv_5fold_accuracy_mean": round(statistics.mean(cv_cat_accs), 4),
            "cv_5fold_accuracy_std": round(statistics.stdev(cv_cat_accs), 4),
            "cv_5fold_macro_f1_mean": round(statistics.mean(cv_cat_f1s), 4),
            "cv_5fold_macro_f1_std": round(statistics.stdev(cv_cat_f1s), 4),
            "baselines": {
                "majority_class": maj_cat,
                "majority_class_accuracy": maj_cat_acc,
                "keyword_rule_accuracy": kw_cat_acc,
                "keyword_rule_macro_f1": kw_cat_f1,
            },
        },
        "priority": {
            "labels": PRIORITY_ORDER,
            "accuracy": prio_acc,
            "within_one_level_accuracy": prio_within_one,
            "macro_f1": prio_macro_f1,
            "confusion_matrix": prio_cm,
            "tuned_thresholds": thresholds,
            "cv_5fold_accuracy_mean": round(statistics.mean(cv_prio_accs), 4),
            "cv_5fold_accuracy_std": round(statistics.stdev(cv_prio_accs), 4),
            "cv_5fold_macro_f1_mean": round(statistics.mean(cv_prio_f1s), 4),
            "cv_5fold_macro_f1_std": round(statistics.stdev(cv_prio_f1s), 4),
            "baselines": {
                "majority_class": maj_prio,
                "majority_class_accuracy": maj_prio_acc,
            },
        },
        "linking": {
            "precision": link_prec,
            "recall": link_rec,
            "gold_pairs": len(gold_pairs),
            "predicted_pairs": len(pred_pairs),
        },
        "extraction": {
            "references": {"precision": ref_prec, "recall": ref_rec},
            "dates": {"precision": date_prec, "recall": date_rec},
        },
        "top_misclassifications": misclassifications,
        "legacy_priority_changes": artifact["legacy_priority_changed"],
        "legacy_total": artifact["legacy_total"],
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with EVAL_JSON_PATH.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    md_lines = [
        "# PulseMail AI — Evaluation Report",
        "",
        f"- **Dataset**: {len(records)} distinct labelled emails (Train: {len(train_records)}, Held-out Test: {len(test_records)})",
        f"- **Legacy Rows Priority Changes**: {artifact['legacy_priority_changed']} / {artifact['legacy_total']}",
        "",
        "## Caveats",
        *[f"- {c}" for c in report["caveats"]],
        "",
        "## Category Classification",
        f"- **Accuracy**: {cat_acc} (Majority baseline: {maj_cat_acc}, Keyword-rule baseline: {kw_cat_acc})",
        f"- **Macro-F1**: {cat_macro_f1} (Keyword-rule baseline: {kw_cat_f1})",
        f"- **5-Fold Grouped CV Accuracy**: {report['category']['cv_5fold_accuracy_mean']} ± {report['category']['cv_5fold_accuracy_std']}",
        f"- **5-Fold Grouped CV Macro-F1**: {report['category']['cv_5fold_macro_f1_mean']} ± {report['category']['cv_5fold_macro_f1_std']}",
        "",
        "## Priority Prediction",
        f"- **Accuracy**: {prio_acc} (Majority baseline: {maj_prio_acc})",
        f"- **Within-One-Level Accuracy**: {prio_within_one}",
        f"- **Macro-F1**: {prio_macro_f1}",
        f"- **5-Fold Grouped CV Accuracy**: {report['priority']['cv_5fold_accuracy_mean']} ± {report['priority']['cv_5fold_accuracy_std']}",
        "",
        "## Thread Linking & Extraction",
        f"- **Thread Linking**: Precision={link_prec}, Recall={link_rec}",
        f"- **Reference Extraction**: Precision={ref_prec}, Recall={ref_rec}",
        f"- **Date Extraction**: Precision={date_prec}, Recall={date_rec}",
    ]
    with EVAL_MD_PATH.open("w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    print(f"Evaluation complete. Reports written to {EVAL_MD_PATH} and {EVAL_JSON_PATH}")
    return report


if __name__ == "__main__":
    run_evaluation()

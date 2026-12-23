# PulseMail AI — Evaluation Report

- **Dataset**: 320 distinct labelled emails (Train: 256, Held-out Test: 64)
- **Legacy Rows Priority Changes**: 80 / 325

## Caveats
- Gold labels in data/labelled_emails.jsonl were authored by the hackathon team, not independently annotated.
- The 325 legacy rows in email_intelligence.db are excluded from accuracy metrics to prevent duplicate-template inflation.
- Suggested-action acceptance rate in Analytics reflects reviewer agreement, not model accuracy.

## Category Classification
- **Accuracy**: 1.0 (Majority baseline: 0.1875, Keyword-rule baseline: 0.9375)
- **Macro-F1**: 1.0 (Keyword-rule baseline: 0.9391)
- **5-Fold Grouped CV Accuracy**: 0.9875 ± 0.0171
- **5-Fold Grouped CV Macro-F1**: 0.9859 ± 0.0193

## Priority Prediction
- **Accuracy**: 0.7031 (Majority baseline: 0.4688)
- **Within-One-Level Accuracy**: 0.9844
- **Macro-F1**: 0.7327
- **5-Fold Grouped CV Accuracy**: 0.6906 ± 0.0404

## Thread Linking & Extraction
- **Thread Linking**: Precision=0.2264, Recall=1.0
- **Reference Extraction**: Precision=0.8605, Recall=1.0
- **Date Extraction**: Precision=1.0, Recall=1.0

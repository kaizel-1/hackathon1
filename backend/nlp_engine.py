import logging
import re
from pathlib import Path
from typing import Dict, List, Optional

import joblib

from .config_loader import get_runtime_categories
from .extractor import extract_all
from .routing import build_next_steps, get_routing_decision
from .urgency import compute_urgency_breakdown, strip_subject_prefixes

logger = logging.getLogger(__name__)

MODEL_PATH = Path(__file__).resolve().parent / "ml" / "model.joblib"

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "you", "your", "from", "have",
    "are", "was", "were", "will", "would", "could", "should", "please", "kindly",
    "hello", "dear", "regards", "thanks", "thank", "best", "team", "hi", "hey",
    "our", "can", "not", "but", "all", "any", "has", "had", "been", "into",
    "about", "more", "than", "also", "very", "just", "here", "there", "when",
}


class EmailIntelligenceEngine:
    def __init__(self):
        self._artifact: Optional[Dict] = None
        self._load_artifact()

    def _load_artifact(self) -> None:
        if MODEL_PATH.exists():
            try:
                self._artifact = joblib.load(MODEL_PATH)
            except Exception as exc:
                logger.warning("Failed to load model artifact %s: %s", MODEL_PATH, exc)
                self._artifact = None

    def _keyword_fallback_category(self, text_lower: str, enabled_cats: List[Dict]) -> Dict:
        best_name = enabled_cats[0]["name"] if enabled_cats else "Work"
        best_hits: List[str] = []
        best_score = -1
        for c in enabled_cats:
            hits = [str(kw) for kw in c.get("keywords", []) if str(kw).lower() in text_lower]
            if len(hits) > best_score:
                best_score = len(hits)
                best_name = c["name"]
                best_hits = hits
        reason = (
            f"Matched category keywords: {', '.join(best_hits[:4])}"
            if best_hits
            else f"Defaulted to {best_name} via keyword fallback"
        )
        return {"category": best_name, "confidence": 0.65, "reason": reason, "model_used": "Keyword-Rule Fallback"}

    def extract_keywords(self, text: str) -> List[str]:
        tokens = re.findall(r"\b[a-zA-Z]{4,}\b", text.lower())
        freq: Dict[str, int] = {}
        for tok in tokens:
            if tok in STOPWORDS:
                continue
            freq[tok] = freq.get(tok, 0) + 1
        ranked = sorted(freq.items(), key=lambda x: (-x[1], x[0]))
        return [w for w, _ in ranked[:7]]

    def _suggested_reply(self, category: str, priority: str, sender_name: str, subject: str, deadlines: List[str]) -> str:
        first_name = sender_name.split()[0] if sender_name and sender_name.strip() else "there"
        dl = f" by {deadlines[0]}" if deadlines else " promptly"
        if category == "Promotions":
            return "No reply needed (promotional email)."
        if category == "Meetings":
            return f"Hi {first_name},\n\nThank you for the invitation regarding \"{subject}\". I confirm my availability and will join as scheduled.\n\nBest regards,\nAarav"
        if category == "Complaints":
            return f"Hi {first_name},\n\nThank you for bringing this to our attention. We are investigating the issue right away and will share a resolution update{dl}.\n\nSincerely,\nSupport & Engineering Team"
        if category == "Finance":
            return f"Hi {first_name},\n\nThank you for the notice regarding \"{subject}\". We are verifying the details and will ensure this is processed{dl}.\n\nBest regards,\nAarav"
        if priority in ("Critical", "High"):
            return f"Hi {first_name},\n\nI have received your message regarding \"{subject}\" and am prioritizing this now. I will complete the requested action{dl}.\n\nBest regards,\nAarav"
        return f"Hi {first_name},\n\nThanks for reaching out about \"{subject}\". I've noted the details and will follow up shortly.\n\nBest regards,\nAarav"

    def analyze(
        self,
        subject: str,
        body: str,
        sender_name: str = "External Sender",
        sender_email: str = "sender@example.com",
        sensitivity: str = "Balanced",
        received_at: Optional[str] = None,
    ) -> Dict:
        enabled_cats = get_runtime_categories(enabled_only=True)
        enabled_names = [c["name"] for c in enabled_cats] or [
            "Work", "Personal", "Finance", "Education", "Promotions", "Meetings", "Complaints"
        ]
        enabled_set = set(enabled_names)

        clean_subj = strip_subject_prefixes(subject)
        combined = f"{clean_subj}. {body}"
        text_lower = combined.lower()

        # 1. Category prediction using enabled categories; fallback if model classes mismatch
        category_reason = ""
        confidence = 0.75
        model_used = "Keyword-Rule Fallback"
        tuned_thresholds = None

        if self._artifact is not None:
            model_classes = set(self._artifact.get("classes", []))
            tuned_thresholds = self._artifact.get("tuned_thresholds")
            if model_classes and model_classes.issubset(enabled_set) and len(model_classes) == len(enabled_set):
                pipe = self._artifact["pipeline"]
                probs = pipe.predict_proba([combined])[0]
                classes = list(pipe.classes_)
                best_idx = int(probs.argmax())
                category = str(classes[best_idx])
                confidence = float(probs[best_idx])
                model_used = "Scikit-learn TF-IDF + LogisticRegression"

                # Top matching keywords or model terms for reason
                cat_obj = next((c for c in enabled_cats if c["name"] == category), None)
                matched_kws = [
                    str(kw) for kw in (cat_obj.get("keywords", []) if cat_obj else [])
                    if str(kw).lower() in text_lower
                ]
                if matched_kws:
                    category_reason = f"Predicted {category} ({int(confidence * 100)}% confidence); matched keywords: {', '.join(matched_kws[:4])}."
                else:
                    category_reason = f"Predicted {category} ({int(confidence * 100)}% confidence) via TF-IDF + LogisticRegression."
            else:
                logger.warning(
                    "Model classes %s do not match enabled categories %s; falling back to keyword rules.",
                    sorted(model_classes), sorted(enabled_set),
                )
                fb = self._keyword_fallback_category(text_lower, enabled_cats)
                category = fb["category"]
                confidence = fb["confidence"]
                category_reason = fb["reason"]
                model_used = fb["model_used"]
        else:
            fb = self._keyword_fallback_category(text_lower, enabled_cats)
            category = fb["category"]
            confidence = fb["confidence"]
            category_reason = fb["reason"]

        # 2. Span-aware extraction
        extraction = extract_all(
            subject=subject,
            body=body,
            received_at=received_at,
            sender_name=sender_name,
        )
        deadlines = [d["text"] for d in extraction["dates"] if d["kind"] == "deadline"]
        if not deadlines and extraction["dates"]:
            deadlines = [d["text"] for d in extraction["dates"][:2]]
        action_items = [a["evidence_span"]["text"] for a in extraction["actions"]]
        keywords = self.extract_keywords(combined)

        # 3. Itemized urgency breakdown
        urg = compute_urgency_breakdown(
            subject=subject,
            body=body,
            sender_name=sender_name,
            sender_email=sender_email,
            category=category,
            deadlines=deadlines,
            sensitivity=sensitivity,
            thresholds=tuned_thresholds,
        )

        # 4. Routing & clean next steps
        routing = get_routing_decision(
            category=category,
            priority=urg["priority"],
            text=combined,
            actions=extraction["actions"],
        )
        next_steps = build_next_steps(
            category=category,
            priority=urg["priority"],
            deadlines=deadlines,
            actions=extraction["actions"],
            references=extraction["references"],
        )
        recommended_action = next_steps[0] if next_steps else routing["reason"]
        suggested_reply = self._suggested_reply(category, urg["priority"], sender_name, subject, deadlines)

        return {
            "category": category,
            "category_reason": category_reason,
            "priority": urg["priority"],
            "urgency_score": urg["urgency_score"],
            "urgency_breakdown": urg["breakdown"],
            "factors_increasing": urg["factors_increasing"],
            "factors_reducing": urg["factors_reducing"],
            "confidence": round(confidence, 2),
            "keywords": keywords,
            "deadlines": deadlines,
            "action_items": action_items,
            "extraction": extraction,
            "routing": routing,
            "next_steps": next_steps,
            "recommended_next_action": recommended_action,
            "explanation": urg["explanation"],
            "suggested_reply": suggested_reply,
            "model_used": model_used,
        }


engine = EmailIntelligenceEngine()

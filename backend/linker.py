import re
from datetime import datetime
from typing import Dict, List, Set, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .database import get_db
from .extractor import extract_entities, extract_references
from .urgency import strip_subject_prefixes


def strip_quoted_replies(body: str) -> str:
    if not body:
        return ""
    # Cut off "On <date>, <person> wrote:" blocks and ">" quoted lines
    cut = re.split(r"\n+On\s+.+?wrote:\s*\n", body, maxsplit=1, flags=re.IGNORECASE)[0]
    lines = [ln for ln in cut.splitlines() if not ln.lstrip().startswith(">")]
    # Also strip trailing Reference ID lines
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n+Reference ID:\s*#\d+\s*$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _sender_domain(email_addr: str) -> str:
    if not email_addr or "@" not in email_addr:
        return ""
    return email_addr.split("@", 1)[1].strip().lower()


def link_emails(
    records: List[Dict],
    high_sim_threshold: float = 0.85,
    low_sim_threshold: float = 0.68,
) -> Dict[str, List[Dict]]:
    """
    Given a list of email dicts (with id, subject, body, sender_email, and optional thread_id/in_reply_to/references),
    returns {email_id: [{target_id, reason, score}, ...]}.
    """
    n = len(records)
    links: Dict[str, List[Dict]] = {str(r["id"]): [] for r in records}
    if n < 2:
        return links

    norm_subjects: List[str] = []
    clean_texts: List[str] = []
    domains: List[str] = []
    refs_list: List[Set[str]] = []
    ents_list: List[Set[str]] = []

    for r in records:
        subj = r.get("subject", "")
        body = strip_quoted_replies(r.get("body", ""))
        ns = strip_subject_prefixes(subj).lower()
        norm_subjects.append(ns)
        clean_texts.append(f"{ns} {body}")
        domains.append(_sender_domain(r.get("sender_email", "")))

        refs = {ref["text"].lower() for ref in extract_references(body, subj)}
        refs_list.append(refs)

        ents, _ = extract_entities(body)
        ents_list.append({e["text"].lower() for e in ents})

    vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
    tfidf = vec.fit_transform(clean_texts)
    sim_matrix = cosine_similarity(tfidf)

    for i in range(n):
        ri = records[i]
        id_i = str(ri["id"])
        for j in range(i + 1, n):
            rj = records[j]
            id_j = str(rj["id"])
            reason = None
            score = float(sim_matrix[i, j])

            # 1. Explicit thread_id or In-Reply-To / References
            tid_i = ri.get("thread_id")
            tid_j = rj.get("thread_id")
            if tid_i and tid_j and tid_i == tid_j:
                reason = "same_thread_id"
                score = max(score, 1.0)
            elif ri.get("in_reply_to") and str(ri.get("in_reply_to")) == id_j:
                reason = "in_reply_to"
                score = max(score, 1.0)
            elif rj.get("in_reply_to") and str(rj.get("in_reply_to")) == id_i:
                reason = "in_reply_to"
                score = max(score, 1.0)
            # 2. Same normalized subject
            elif norm_subjects[i] and norm_subjects[i] == norm_subjects[j]:
                reason = "same_normalized_subject"
                score = max(score, 0.95)
            # 3. Shared reference number
            elif refs_list[i] & refs_list[j]:
                reason = "shared_reference"
                score = max(score, 0.9)
            # 4. High TF-IDF cosine similarity (near-duplicates link on similarity alone)
            elif score >= high_sim_threshold:
                reason = "tfidf_near_duplicate"
            # 5. Weaker TF-IDF similarity + shared sender domain, reference, or entity
            elif score >= low_sim_threshold:
                shared_domain = domains[i] and domains[i] == domains[j]
                shared_ent = bool(ents_list[i] & ents_list[j])
                if shared_domain or shared_ent:
                    reason = "tfidf_similarity_plus_context"

            if reason:
                is_dup = reason in ("same_normalized_subject", "tfidf_near_duplicate") or score >= 0.85
                links[id_i].append({
                    "target_id": rj["id"],
                    "reason": reason,
                    "score": round(score, 3),
                    "is_potential_duplicate": is_dup,
                })
                links[id_j].append({
                    "target_id": ri["id"],
                    "reason": reason,
                    "score": round(score, 3),
                    "is_potential_duplicate": is_dup,
                })

    return links


def build_clusters(records: List[Dict], links: Dict[str, List[Dict]]) -> List[List]:
    """Union-find connected components over linked records."""
    adj: Dict[str, Set[str]] = {str(r["id"]): set() for r in records}
    for src, items in links.items():
        for it in items:
            t = str(it["target_id"])
            adj[src].add(t)
            adj[t].add(src)

    visited: Set[str] = set()
    clusters: List[List[str]] = []
    for node in adj:
        if node in visited:
            continue
        stack = [node]
        comp = []
        visited.add(node)
        while stack:
            curr = stack.pop()
            comp.append(curr)
            for nxt in adj[curr]:
                if nxt not in visited:
                    visited.add(nxt)
                    stack.append(nxt)
        clusters.append(comp)
    return clusters


def rebuild_inbox_links_table() -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as conn:
        cur = conn.cursor()
        rows = cur.execute("SELECT id, sender_email, subject, body FROM emails ORDER BY id ASC").fetchall()
        records = [dict(r) for r in rows]
        links = link_emails(records)

        cur.execute("DELETE FROM email_links")
        batch: List[Tuple] = []
        for src_str, targets in links.items():
            src_id = int(src_str)
            for t in targets:
                batch.append((src_id, int(t["target_id"]), t["reason"], float(t["score"]), now))
        cur.executemany(
            "INSERT INTO email_links (source_email_id, target_email_id, reason, score, created_at) VALUES (?, ?, ?, ?, ?)",
            batch,
        )
        return len(batch)

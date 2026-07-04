"""
Structured audit log. Stores entries as JSON lines in audit_log.jsonl.
Each submission and each appeal writes an entry here.
"""
import json
import os
from datetime import datetime, timezone

LOG_PATH = os.path.join(os.path.dirname(__file__), "audit_log.jsonl")

_content_store = {}


def log_submission(content_id, creator_id, attribution, confidence,
                    llm_score, stylometry_score, label):
    entry = {
        "content_id": content_id,
        "creator_id": creator_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "attribution": attribution,
        "confidence": confidence,
        "llm_score": llm_score,
        "stylometry_score": stylometry_score,
        "label": label,
        "status": "classified",
        "appeal_reasoning": None,
    }
    _content_store[content_id] = entry
    _append(entry)
    return entry


def log_appeal(content_id, creator_reasoning):
    original = _content_store.get(content_id)
    if original is None:
        return None

    original["status"] = "under_review"
    original["appeal_reasoning"] = creator_reasoning
    original["appeal_timestamp"] = datetime.now(timezone.utc).isoformat()

    appeal_entry = {
        "content_id": content_id,
        "event": "appeal",
        "timestamp": original["appeal_timestamp"],
        "creator_reasoning": creator_reasoning,
        "status": "under_review",
    }
    _append(appeal_entry)
    return original


def get_content(content_id):
    return _content_store.get(content_id)


def get_recent_entries(limit=50):
    if not os.path.exists(LOG_PATH):
        return []
    with open(LOG_PATH, "r") as f:
        lines = f.readlines()
    entries = [json.loads(line) for line in lines[-limit:]]
    return entries


def _append(entry):
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")
import os
import uuid
from flask import Flask, request, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from dotenv import load_dotenv

from signals import get_llm_signal
from stylometry import get_stylometry_signal
from scoring import combine_scores, get_label
import audit_log

load_dotenv()

app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)


@app.route("/submit", methods=["POST"])
@limiter.limit("10 per minute;100 per day")
def submit():
    data = request.get_json(force=True)
    text = data.get("text", "")
    creator_id = data.get("creator_id", "unknown")

    if not text.strip():
        return jsonify({"error": "text field is required"}), 400

    content_id = str(uuid.uuid4())

    llm_score = get_llm_signal(text)
    stylometry_score = get_stylometry_signal(text)
    confidence = combine_scores(llm_score, stylometry_score)
    attribution, label = get_label(confidence)

    audit_log.log_submission(
        content_id=content_id,
        creator_id=creator_id,
        attribution=attribution,
        confidence=confidence,
        llm_score=llm_score,
        stylometry_score=stylometry_score,
        label=label,
    )

    return jsonify({
        "content_id": content_id,
        "attribution": attribution,
        "confidence": confidence,
        "label": label,
    })


@app.route("/appeal", methods=["POST"])
def appeal():
    data = request.get_json(force=True)
    content_id = data.get("content_id")
    creator_reasoning = data.get("creator_reasoning", "")

    if not content_id:
        return jsonify({"error": "content_id is required"}), 400

    updated = audit_log.log_appeal(content_id, creator_reasoning)
    if updated is None:
        return jsonify({"error": "content_id not found"}), 404

    return jsonify({
        "content_id": content_id,
        "status": updated["status"],
    })


@app.route("/log", methods=["GET"])
def get_log():
    return jsonify({"entries": audit_log.get_recent_entries()})


if __name__ == "__main__":
    app.run(debug=True, port=5001)
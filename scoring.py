"""
Confidence scoring: combines the two signals into a single score and maps
that score to a transparency label, per planning.md thresholds.
"""

LLM_WEIGHT = 0.6
STYLOMETRY_WEIGHT = 0.4

HIGH_AI_THRESHOLD = 0.75
HIGH_HUMAN_THRESHOLD = 0.35

LABELS = {
    "likely_ai": (
        "This content has been flagged as likely AI-generated based on "
        "automated analysis. Confidence: {score}."
    ),
    "likely_human": (
        "This content appears to be human-written based on automated "
        "analysis. Confidence: {score}."
    ),
    "uncertain": (
        "Our system could not confidently determine whether this content is "
        "AI-generated or human-written. Confidence: {score}. The creator has "
        "the right to appeal this classification."
    ),
}


def combine_scores(llm_score: float, stylometry_score: float) -> float:
    combined = (LLM_WEIGHT * llm_score) + (STYLOMETRY_WEIGHT * stylometry_score)
    return round(combined, 4)


def get_label(confidence: float):
    """
    Returns (attribution, label_text) tuple.
    """
    if confidence >= HIGH_AI_THRESHOLD:
        attribution = "likely_ai"
    elif confidence <= HIGH_HUMAN_THRESHOLD:
        attribution = "likely_human"
    else:
        attribution = "uncertain"

    label_text = LABELS[attribution].format(score=confidence)
    return attribution, label_text
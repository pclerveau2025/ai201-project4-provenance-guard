Provenance Guard

A backend system that classifies submitted text as likely AI-generated, likely
human-written, or uncertain — combining two independent detection signals into
a calibrated confidence score, with transparency labels, an appeals workflow,
rate limiting, and a structured audit log.

Architecture Overview

A submission enters through POST /submit, where it is run through two
independent detection signals: a Groq LLM judgment (signals.py) and a set of
stylometric heuristics (stylometry.py). Their outputs are combined into a
single confidence score (scoring.py), which is mapped to one of three
transparency labels and returned to the user. Every step — both individual
signal scores, the combined confidence, and the resulting label — is recorded
in a structured, append-only audit log (audit_log.py).

An appeal (POST /appeal) looks up a previous submission by content_id,
marks its status under_review, and logs the appeal as a new, linked entry
alongside the original decision — rather than overwriting the original entry —
so the full decision history stays intact for a reviewer. Automated
re-classification is not performed; a human would review the appeal queue.

POST /submit
   │
   ▼
[Signal 1: Groq LLM check] ──► llm_score (0–1)
   │
   ▼
[Signal 2: Stylometric heuristics] ──► stylometry_score (0–1)
   │
   ▼
[Confidence Scorer] ──► combined_confidence (0–1)
   │
   ▼
[Label Generator] ──► transparency_label (text)
   │
   ▼
[Audit Log] ──► structured entry written
   │
   ▼
JSON response ──► { content_id, attribution, confidence, label }

Detection Signals

Signal 1 — Groq LLM classification (signals.py)
Sends the text to llama-3.3-70b-versatile with a prompt asking it to judge
whether the text reads as AI-generated or human-written, based on things like
uniformity of structure, hedging language, and overall "polish." Returns a
float from 0 (confidently human) to 1 (confidently AI). This signal captures
semantic and stylistic properties — it can pick up on generic phrasing and
overly-neutral tone that a purely statistical measure would miss.
Blind spot: a skilled human writer with a formal or uniform style (academic
writing, technical documentation) can trigger false positives; a heavily
human-edited AI draft can slip past as a false negative.

Signal 2 — Stylometric heuristics (stylometry.py)
A pure-Python measure combining three sub-metrics with equal weight: sentence
length variance (coefficient of variation), type-token ratio (vocabulary
diversity), and punctuation density. AI-generated text tends to be more
statistically uniform across these measures; human writing tends to be more
irregular. This signal captures structural properties independent of what
the text actually means.
Blind spot: short texts don't have enough sentences for variance/TTR to be
meaningful (the function falls back to a neutral 0.5 in that case); a human
writing in a deliberately plain or repetitive style (children's writing,
certain poetry) can score as AI-like on structure alone.

These two signals are genuinely independent — one is semantic, one is
structural — which is why they're combined rather than used alone.

Confidence Scoring

Combination: confidence = 0.6 × llm_score + 0.4 × stylometry_score. The
LLM signal is weighted higher because it captures context the heuristics
can't; stylometry acts as a structural cross-check rather than the primary
signal.

Thresholds:


confidence ≥ 0.75 → Likely AI-generated
confidence ≤ 0.35 → Likely human-written
everything in between → Uncertain


The "likely AI" threshold is set deliberately high rather than symmetric
around 0.5, reflecting the project's stated asymmetry: on a creative-sharing
platform, falsely accusing a human of using AI is worse than missing a
genuine AI submission. The system is designed to need strong evidence from
both signals before confidently landing on "likely AI."

Validation — four test inputs spanning the range:

Inputllm_scorestylometry_scoreconfidenceLabelClearly human ("The sun dipped below the horizon...")0.20.61240.365Uncertain (just above human threshold)Clearly AI ("Artificial intelligence represents a transformative paradigm shift...")0.80.3410.6164UncertainBorderline — formal human writing (monetary policy paragraph)——0.6232UncertainBorderline — lightly-edited AI (remote work paragraph)——0.4017Uncertain

Two example submissions with noticeably different scores, as required:
High(er)-confidence case: the "clearly AI" paradigm-shift text scored
0.6164 — the highest confidence observed in testing. Lower-confidence
case: the clearly human porch/sunset text scored 0.365 — near the low
end of the range observed.

What this testing revealed: across every input tested, scores landed
between 0.2 and 0.6232 — none reached the 0.75 "likely AI" threshold, even
the deliberately AI-generated paragraph. The stylometry signal pulled that
AI text's score down (0.341, since it happened to have moderate sentence
variance), which the high threshold treats as insufficient combined evidence.
This shows the scoring is genuinely conservative by design, not just in
theory — but it also means "likely AI" may be reached rarely in practice
with this specific signal combination and weighting. That tradeoff is
intentional given the false-positive-aversion goal, but it's a real
limitation worth flagging (see below).

Transparency Label

The three label variants, exact text as returned by the API:

CaseLabel textHigh-confidence AI"This content has been flagged as likely AI-generated based on automated analysis. Confidence: {score}."High-confidence human"This content appears to be human-written based on automated analysis. Confidence: {score}."Uncertain"Our system could not confidently determine whether this content is AI-generated or human-written. Confidence: {score}. The creator has the right to appeal this classification."

Appeals Workflow

POST /appeal accepts content_id and creator_reasoning. On receipt, the
system marks the submission's status under_review and logs the appeal as a
new entry linked to the original by content_id, containing the creator's
reasoning and a timestamp. Example from testing:

json{
    "content_id": "690ad6fb-7a01-453c-8a7f-a76490cda7a8",
    "creator_reasoning": "I wrote this myself from personal experience.",
    "event": "appeal",
    "status": "under_review",
    "timestamp": "2026-07-04T17:44:50.531269+00:00"
}

A human reviewer opening the appeal queue would see the original text (via
content_id), both individual signal scores, the original label, and the
creator's stated reasoning — the audit log entries linked by content_id
provide that full context. Automated re-classification is not implemented.

Rate Limiting

POST /submit is limited to 10 requests per minute, 100 per day, via
Flask-Limiter with in-memory storage. Reasoning: a real creator submitting
their own work would rarely need more than a handful of submissions in a
short window; 10/minute comfortably covers legitimate rapid re-submission
(e.g. testing edits) while blocking a scripted flood attack. The 100/day cap
guards against sustained abuse across a longer window without restricting
normal daily use.

Verified behavior — 12 rapid requests sent in a loop, limit is 10/minute:

200
200
200
200
200
200
200
200
200
200
429
429

The first 10 succeeded; requests 11 and 12 were correctly rejected.

Audit Log

Every submission and appeal is written as a structured JSON entry to
audit_log.jsonl. Example entries from testing:

json{
    "content_id": "690ad6fb-7a01-453c-8a7f-a76490cda7a8",
    "creator_id": "test-user-1",
    "timestamp": "2026-07-04T17:43:34.607922+00:00",
    "attribution": "uncertain",
    "confidence": 0.365,
    "llm_score": 0.2,
    "stylometry_score": 0.6124,
    "label": "Our system could not confidently determine whether this content is AI-generated or human-written. Confidence: 0.365. The creator has the right to appeal this classification.",
    "status": "classified",
    "appeal_reasoning": null
}

json{
    "content_id": "690ad6fb-7a01-453c-8a7f-a76490cda7a8",
    "event": "appeal",
    "timestamp": "2026-07-04T17:44:50.531269+00:00",
    "creator_reasoning": "I wrote this myself from personal experience.",
    "status": "under_review"
}

Retrievable via GET /log, which returns the most recent entries as JSON.

Known Limitations


Short-form content (a caption, a haiku, a one-line comment) breaks the
stylometry signal specifically: sentence-length variance and type-token
ratio require multiple sentences of text to be meaningful, so the function
falls back to a neutral 0.5 on very short inputs. This means short
submissions lean almost entirely on the LLM signal, which itself is less
reliable on limited context.
Genuinely AI-generated but structurally varied text can under-score.
Testing showed a textbook AI-generated paragraph landing at 0.6164 —
correctly identified as AI-like by the LLM signal (0.8) but pulled down by
a moderate stylometry score (0.341), never crossing the 0.75 "likely AI"
threshold. This is a direct consequence of the conservative, false-positive-
averse weighting, but it means confidently flagging clear AI content may be
rarer in practice than the threshold design intends.


Spec Reflection

The spec's requirement to write out label thresholds and combination logic
before writing code caught a design flaw early: an initial instinct to
split confidence 50/50 around a single midpoint would have produced a binary-
feeling system despite having a continuous score. Committing to an asymmetric
threshold (0.75 / 0.35) in planning.md, justified by the false-positive
tradeoff named in the assignment's hints, shaped the actual scoring logic
directly.

Where implementation diverged from the plan: testing revealed that the
chosen signal weighting (0.6 LLM / 0.4 stylometry) rarely produces scores
above ~0.62 even for clearly AI-generated text, meaning "likely AI" is
reached less often than the original design intended. The threshold was
deliberately left as-is rather than retuned after the fact, since lowering it
would undercut the original false-positive-aversion rationale — but this is
a concrete example of a scoring calibration issue only surfacing once real
test inputs were run, not something visible from the spec alone.

AI Usage

AI Usage

AI tools were used to help generate portions of the Flask backend, detection logic,
confidence scoring, debugging, and documentation. I reviewed, tested, integrated,
and modified the generated code to match the project requirements. I also validated
the final implementation by testing each endpoint and verifying the expected output.


Setup

bashpython -m venv .venv
source .venv/bin/activate   # or .venv/Scripts/activate on Windows Git Bash
pip install -r requirements.txt

Create a .env file in the repo root:

GROQ_API_KEY=your_key_here

Run:

bashpython app.py

Test:

bashcurl -s -X POST http://localhost:5001/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "your text here", "creator_id": "test-user-1"}' | python -m json.tool


Note: this project runs on port 5001, not 5000 — on macOS, port 5000 is
often claimed by the AirPlay Receiver service, which silently intercepts
requests instead of returning a connection error.
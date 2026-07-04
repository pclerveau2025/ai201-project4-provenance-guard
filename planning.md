
markdown# Provenance Guard — Planning

## Architecture

### Submission flow
POST /submit
│
▼
[Signal 1: Groq LLM check] ──► ai_likelihood_score (0–1)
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
[Audit Log] ──► structured entry written (content_id, both scores, label)
│
▼
JSON response ──► { content_id, attribution, confidence, label }

### Appeal flow
POST /appeal { content_id, creator_reasoning }
│
▼
[Lookup content_id in store]
│
▼
[Update status → "under_review"]
│
▼
[Audit Log] ──► append appeal entry (linked to original content_id)
│
▼
JSON response ──► { content_id, status: "under_review" }

Narrative: A submission enters through `/submit`, where it's run through two independent
detection signals — a Groq LLM judgment and a set of stylometric heuristics. Their outputs
are combined into a single confidence score, which is mapped to one of three transparency
labels and returned to the user, with every step recorded in the audit log. An appeal
re-opens a previously logged submission by `content_id`, marks it `under_review`, and
records the creator's reasoning alongside the original decision — no re-classification
happens automatically.

## Detection Signals

**Signal 1 — Groq LLM classification**
- Measures: holistic semantic/stylistic coherence — does the text *read* like typical AI
  output (uniform structure, hedging phrases, generic transitions) or human writing.
- Output: float 0–1 (`ai_likelihood_score`), where 1.0 = confidently AI-like.
- Blind spot: a skilled human writer with formal/uniform style (e.g. academic, technical)
  can trigger false positives; a heavily-edited AI draft can trigger false negatives.

**Signal 2 — Stylometric heuristics**
- Measures: statistical structure of the text — sentence length variance, type-token ratio
  (vocabulary diversity), punctuation density.
- Output: float 0–1 (`stylometry_score`), where 1.0 = highly uniform (AI-like).
- Blind spot: short texts don't have enough sentences for variance/TTR to be meaningful;
  a human writing in a deliberately plain, repetitive style (children's book, poem) can
  score as AI-like.

**Combining them:** `combined_confidence = 0.6 * ai_likelihood_score + 0.4 * stylometry_score`.
LLM signal is weighted higher because it captures semantic context that heuristics miss;
stylometry acts as a structural cross-check.

## Uncertainty Representation

- `combined_confidence >= 0.75` → **"Likely AI-generated"**
- `combined_confidence <= 0.35` → **"Likely human-written"**
- everything in between → **"Uncertain"**

Rationale: false positives (calling a human AI) are worse than false negatives on a
creative platform, so the "likely AI" threshold is set deliberately high (0.75) rather
than symmetric around 0.5 — the system should need strong evidence before confidently
accusing a human-written piece.

## Transparency Label Variants (exact text)

| Case | Label text |
|---|---|
| High-confidence AI | "This content has been flagged as likely AI-generated based on automated analysis. Confidence: {score}." |
| High-confidence human | "This content appears to be human-written based on automated analysis. Confidence: {score}." |
| Uncertain | "Our system could not confidently determine whether this content is AI-generated or human-written. Confidence: {score}. The creator has the right to appeal this classification." |

## Appeals Workflow

- Anyone submitting under a `creator_id` can appeal a decision tied to their `content_id`.
- Appeal payload: `content_id`, `creator_reasoning` (free text).
- On receipt: status → `"under_review"`, appeal entry logged with timestamp and reasoning,
  linked to the original audit log entry via `content_id`.
- A human reviewer opening the appeal queue would see: original text, both signal scores,
  original label, and the creator's reasoning — enough context to make a manual call.

## Anticipated Edge Cases

1. Short-form content (e.g. a haiku or a one-line caption) — stylometric signal (sentence
   variance, TTR) is meaningless on so little text, so the combined score leans entirely
   on the LLM signal, which itself is less reliable on very short inputs.
2. Non-native English writing with simplified, repetitive sentence structure — may score
   high on the stylometry heuristic (low variance) despite being entirely human-written.

## AI Tool Plan

- **M3**: Provide the "Detection Signals" section + architecture diagram. Ask for a Flask
  skeleton with `POST /submit` stub + the Groq signal function. Verify by calling the
  signal function directly on test strings before wiring into the route.
- **M4**: Provide "Detection Signals" + "Uncertainty Representation" + diagram. Ask for the
  stylometry function + confidence-combination logic. Verify against the 4 test inputs
  (clearly AI, clearly human, 2 borderline) — check thresholds match this doc.
- **M5**: Provide "Transparency Label" + "Appeals Workflow" + diagram. Ask for the label
  generator + `/appeal` endpoint. Verify all 3 label variants are reachable and an appeal
  correctly sets `status = "under_review"` in the log.
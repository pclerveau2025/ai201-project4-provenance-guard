"""
Detection Signal 2: Stylometric heuristics.

Pure-Python statistical measures of text structure. AI-generated text tends
to be more uniform (low sentence-length variance, higher repeated-vocab
patterns); human writing tends to be more irregular.

Returns a float in [0, 1] where 1.0 = highly uniform / AI-like.
"""
import re
import statistics


def _split_sentences(text):
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s for s in sentences if s.strip()]


def _sentence_length_variance_score(sentences):
    if len(sentences) < 2:
        return 0.5
    lengths = [len(s.split()) for s in sentences]
    mean_len = statistics.mean(lengths)
    if mean_len == 0:
        return 0.5
    stdev = statistics.pstdev(lengths)
    coeff_var = stdev / mean_len
    score = max(0.0, 1.0 - (coeff_var / 0.6))
    return min(1.0, score)


def _type_token_ratio_score(text):
    words = re.findall(r"\b\w+\b", text.lower())
    if len(words) < 5:
        return 0.5
    ttr = len(set(words)) / len(words)
    score = max(0.0, 1.0 - ((ttr - 0.4) / 0.45))
    return min(1.0, max(0.0, score))


def _punctuation_density_score(text):
    if len(text) == 0:
        return 0.5
    punct_count = len(re.findall(r"[,;:-]", text))
    density = punct_count / max(1, len(text.split()))
    target = 0.15
    deviation = abs(density - target)
    score = max(0.0, 1.0 - (deviation / 0.3))
    return min(1.0, score)


def get_stylometry_signal(text: str) -> float:
    """
    Returns stylometry_score: float in [0, 1].
    1.0 = highly uniform (AI-like), 0.0 = highly irregular (human-like).
    Combines three sub-metrics with equal weight.
    """
    sentences = _split_sentences(text)

    len_var_score = _sentence_length_variance_score(sentences)
    ttr_score = _type_token_ratio_score(text)
    punct_score = _punctuation_density_score(text)

    return round((len_var_score + ttr_score + punct_score) / 3, 4)


if __name__ == "__main__":
    test_ai = (
        "Artificial intelligence represents a transformative paradigm shift in "
        "modern society. It is important to note that while the benefits of AI "
        "are numerous, it is equally essential to consider the ethical implications. "
        "Furthermore, stakeholders across various sectors must collaborate to "
        "ensure responsible deployment."
    )
    test_human = (
        "ok so i finally tried that new ramen place downtown and honestly? "
        "underwhelming. the broth was fine but they put WAY too much sodium in it "
        "and i was thirsty for like three hours after. my friend got the spicy "
        "version and said it was better. probably won't go back unless someone "
        "drags me there"
    )
    print("AI-ish text stylometry score:", get_stylometry_signal(test_ai))
    print("Human-ish text stylometry score:", get_stylometry_signal(test_human))
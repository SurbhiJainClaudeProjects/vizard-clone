from config import MIN_CLIP_DURATION, MAX_CLIP_DURATION, TARGET_CLIP_COUNT

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "it", "this", "that", "was", "are",
    "be", "been", "being", "have", "has", "had", "do", "does", "did",
    "will", "would", "could", "should", "may", "might", "shall", "can",
    "not", "no", "nor", "so", "yet", "both", "either", "neither",
    "i", "we", "you", "he", "she", "they", "me", "us", "him", "her",
    "them", "my", "our", "your", "his", "its", "their",
}

HOOK_WORDS = {
    "secret", "mistake", "never", "always", "why", "how", "fail", "failure",
    "success", "truth", "real", "actually", "shocking", "important", "key",
    "critical", "best", "worst", "most", "people", "money", "time", "life",
    "change", "stop", "start", "wrong", "right", "simple", "easy", "hard",
    "problem", "solution", "reason", "fact", "believe", "know", "think",
    "understand", "discover", "reveal", "expose", "warning", "danger",
}

SENTENCE_ENDINGS = {'.', '?', '!'}


def _ends_sentence(word: str) -> bool:
    return word.rstrip().endswith(tuple(SENTENCE_ENDINGS))


def _group_into_sentences(words: list) -> list:
    """Returns list of sentence dicts: {words: [...], start, end}"""
    sentences = []
    current = []
    for w in words:
        current.append(w)
        if _ends_sentence(w["word"]) or (
            current and w["start"] - current[-1]["end"] > 1.5
        ):
            if current:
                sentences.append({
                    "words": current,
                    "start": current[0]["start"],
                    "end": current[-1]["end"],
                })
                current = []
    if current:
        sentences.append({
            "words": current,
            "start": current[0]["start"],
            "end": current[-1]["end"],
        })
    return sentences


def _score_window(window_words: list, duration: float, starts_clean: bool, ends_clean: bool) -> float:
    if duration < 1:
        return 0.0

    # Metric 1: Speech density (words per second)
    density_raw = len(window_words) / duration
    # Normalize: ~3 words/sec is very dense speech
    density_score = min(density_raw / 3.0, 1.0)

    # Metric 2: Sentence completeness
    completeness = 1.0
    if not starts_clean:
        completeness -= 0.4
    if not ends_clean:
        completeness -= 0.4
    completeness = max(completeness, 0.0)

    # Metric 3: Lexical diversity
    lower_words = [w["word"].lower().strip(".,!?;:\"'") for w in window_words]
    content_words = [w for w in lower_words if w and w not in STOPWORDS]
    if content_words:
        diversity = len(set(content_words)) / len(content_words)
    else:
        diversity = 0.0

    # Metric 4: Hook word presence
    hook_matches = sum(1 for w in lower_words if w in HOOK_WORDS)
    hook_score = min(hook_matches / 3.0, 1.0)

    return (
        0.35 * density_score +
        0.30 * completeness +
        0.20 * diversity +
        0.15 * hook_score
    )


def select_clips(words: list, video_duration: float) -> list:
    """
    Returns list of clip dicts sorted by score desc:
    [{start, end, duration, score, words, title_excerpt}]
    """
    if not words:
        return []

    sentences = _group_into_sentences(words)
    if not sentences:
        return []

    candidates = []

    # Try each sentence as a potential window start
    for start_idx, start_sent in enumerate(sentences):
        window_start = start_sent["start"]

        # Extend window by adding sentences until we exceed MAX_CLIP_DURATION
        for end_idx in range(start_idx, len(sentences)):
            end_sent = sentences[end_idx]
            window_end = end_sent["end"]
            duration = window_end - window_start

            if duration > MAX_CLIP_DURATION:
                break
            if duration < MIN_CLIP_DURATION:
                continue

            # Collect words in window
            window_words = []
            for sent in sentences[start_idx:end_idx + 1]:
                window_words.extend(sent["words"])

            starts_clean = start_idx == 0 or _ends_sentence(sentences[start_idx - 1]["words"][-1]["word"])
            ends_clean = _ends_sentence(end_sent["words"][-1]["word"])

            score = _score_window(window_words, duration, starts_clean, ends_clean)

            # Generate excerpt from first few words
            excerpt_words = [w["word"] for w in window_words[:10]]
            excerpt = " ".join(excerpt_words).strip()

            candidates.append({
                "start": round(window_start, 3),
                "end": round(window_end, 3),
                "duration": round(duration, 3),
                "score": round(score, 4),
                "words": window_words,
                "title_excerpt": excerpt,
            })

    if not candidates:
        return []

    # Sort by score descending, pick top non-overlapping clips
    candidates.sort(key=lambda c: c["score"], reverse=True)

    selected = []
    for cand in candidates:
        # Check overlap with already-selected clips (require 5s gap)
        overlaps = False
        for sel in selected:
            if not (cand["end"] + 5 <= sel["start"] or cand["start"] >= sel["end"] + 5):
                overlaps = True
                break
        if not overlaps:
            selected.append(cand)
        if len(selected) >= TARGET_CLIP_COUNT:
            break

    # Sort by start time for natural ordering
    selected.sort(key=lambda c: c["start"])

    # Add clip index
    for i, clip in enumerate(selected):
        clip["clip_id"] = i

    return selected

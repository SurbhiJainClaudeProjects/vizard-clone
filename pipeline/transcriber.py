import json
import os

_model = None


def get_model(size="base"):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(size, device="cpu", compute_type="int8")
    return _model


def transcribe(audio_path: str, model_size: str = "base", progress_callback=None) -> list:
    """
    Returns list of word dicts: [{word, start, end, probability}]
    """
    model = get_model(model_size)

    segments_gen, info = model.transcribe(
        audio_path,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=500),
    )

    total_duration = info.duration or 1.0
    words = []

    for segment in segments_gen:
        if progress_callback:
            pct = int((segment.start / total_duration) * 100)
            progress_callback(pct, f"Transcribing... {segment.start:.0f}s / {total_duration:.0f}s")

        if segment.words:
            for word in segment.words:
                w = word.word.strip()
                if not w:
                    continue
                words.append({
                    "word": w,
                    "start": round(word.start, 3),
                    "end": round(word.end, 3),
                    "probability": round(word.probability, 3),
                })

    return words


def save_transcript(words: list, path: str):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(words, f, ensure_ascii=False, indent=2)


def load_transcript(path: str) -> list:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

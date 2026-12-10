"""Weighted confidence estimation with an audio-only study baseline."""
import json
import os
from functools import lru_cache
from pathlib import Path

from shared.confidence import DEFAULT_WEIGHTS, validate_weights


@lru_cache(maxsize=1)
def configured_weights():
    path = os.getenv("CONFIDENCE_WEIGHTS_FILE", "").strip()
    return validate_weights(json.loads(Path(path).read_text(encoding="utf-8"))) if path else DEFAULT_WEIGHTS


def clamp(v):return max(0.,min(100.,float(v)))
def confidence(audio,rhythm,gaze=None):
    # Provenance: user-defined heuristic defaults; adjust based on consented human-rated study.
    filler=clamp(100-12*audio["filler_rate_per_minute"])
    pause=clamp(100-9*audio["pause_rate_per_minute"])
    sec=audio.get("speech_word_span_seconds", audio["recording_duration_seconds"])
    duration=clamp(100*min(sec/30,1))
    r=clamp(rhythm["score"])
    subs={"filler":filler,"pause":pause,"duration":duration,"rhythm_proxy":r}
    study_weights = configured_weights()
    audio_keys = ("filler", "pause", "duration")
    baseline = sum(subs[key] * DEFAULT_WEIGHTS[key] for key in audio_keys)
    baseline /= sum(DEFAULT_WEIGHTS[key] for key in audio_keys)
    if gaze and gaze.get("eye_contact_ratio") is not None:
        subs["eye_gaze_proxy"]=clamp(100*(.7*gaze["eye_contact_ratio"]+.3*gaze["gaze_stability"]))
    weights = {key: study_weights[key] for key in subs}
    # Do not fabricate missing gaze; a partial audio-only value is marked incomplete
    score=sum(weights[k]*v for k,v in subs.items())/sum(weights.values())
    return {
        "score": round(score, 2),
        "audio_baseline_score": round(baseline, 2),
        "calibrated": study_weights is not DEFAULT_WEIGHTS,
        "subscores": {key: round(value, 2) for key, value in subs.items()},
        "weights": weights,
        "complete_multimodal": "eye_gaze_proxy" in subs,
        "method": "weighted confidence estimate",
    }

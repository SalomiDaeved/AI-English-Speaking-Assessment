"""Temporal and amplitude inputs for independently rated rhythm regularity."""
import os
from functools import lru_cache
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import find_peaks


SAMPLE_RATE = 16000
HOP = 160
FRAMES = 1200


def windows(audio, windows_size=FRAMES * HOP):
    # Use a fixed time axis so contraction and expansion preserve timing information.
    for start in range(0, len(audio), windows_size):
        segment = audio[start:start + windows_size]
        if len(segment) < 2 * SAMPLE_RATE:
            continue
        rms = librosa.feature.rms(y=segment, frame_length=640, hop_length=HOP)[0][:FRAMES]
        rms /= max(float(rms.max()), 1e-6)
        peaks, _ = find_peaks(rms, distance=8, prominence=.08)
        trace = np.zeros((FRAMES, 3), dtype=np.float32)
        trace[:len(rms), 0] = rms
        # Envelope peaks approximate syllabic nuclei; the model can learn inter-peak timing.
        trace[peaks, 1] = 1
        trace[:len(rms), 2] = 1
        yield trace


@lru_cache(maxsize=1)
def configured_model():
    location = os.getenv("RHYTHM_REGULARITY_MODEL", "").strip()
    if not location:
        return None
    from tensorflow.keras.models import load_model

    return load_model(Path(location), compile=False)


def regularity_score(audio):
    model = configured_model()
    features = list(windows(audio)) if model is not None else []
    if not features:
        return None
    predictions = np.clip(model.predict(np.stack(features), verbose=0).reshape(-1) * 100, 0, 100)
    return {
        "score": round(float(predictions.mean()), 2),
        "segment_scores": predictions.round(2).tolist(),
        "model": "participant-rated rhythm regularity CNN",
        "score_type": "rhythm regularity",
    }

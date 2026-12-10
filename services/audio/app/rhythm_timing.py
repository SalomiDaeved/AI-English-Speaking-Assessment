"""Experimental vowel-duration variability estimate from speech audio."""
import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks

RATE = 16000
MAX_SAMPLES = 10 * RATE


def acoustic_features(audio):
    if len(audio) < 2 * RATE:
        return None
    frames = np.lib.stride_tricks.sliding_window_view(audio, 400)[::160]
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    peak = float(np.max(rms))
    if peak < 1e-4:
        return None
    rms /= peak
    active = frames[rms > .08]
    if len(active) < 30:
        return None
    changes = np.abs(np.diff(rms))
    peaks, properties = find_peaks(rms, distance=8, prominence=.08, width=1)
    if len(peaks) < 4:
        return None
    intervals = np.diff(peaks) / 100
    widths = properties["widths"] / 100
    pairs = np.abs(np.diff(widths)) / ((widths[:-1] + widths[1:]) / 2)
    spectrum = np.abs(np.fft.rfft(active * np.hanning(400), axis=1)) ** 2
    low_fraction = spectrum[:, 2:21].sum(axis=1) / np.maximum(spectrum.sum(axis=1), 1e-12)
    return np.array([
        len(peaks) / (len(audio) / RATE), np.mean(rms > .08), np.median(rms),
        np.std(rms), np.mean(changes), np.std(changes), np.median(intervals),
        np.std(intervals), np.median(widths), np.std(widths), np.mean(pairs),
        np.mean(low_fraction), np.std(low_fraction), len(audio) / RATE,
    ])


@lru_cache(maxsize=1)
def timing_model():
    path = os.getenv("RHYTHM_TIMING_MODEL", "").strip()
    if not path:
        return None
    model = json.loads(Path(path).read_text(encoding="utf-8"))
    if model["target"] != "vowel_duration_npvi_v1":
        raise ValueError("Invalid rhythm timing model target")
    return model


def predict(model, features):
    standardized = (features - model["mean"]) / model["scale"]
    return np.clip(standardized @ model["coefficients"] + model["intercept"], 0, 200)


def estimate_timing(audio):
    model = timing_model()
    if model is None:
        return None
    features = [
        item for start in range(0, len(audio), MAX_SAMPLES)
        if (item := acoustic_features(audio[start:start + MAX_SAMPLES])) is not None
    ]
    if not features:
        return None
    return {
        "vowel_duration_npvi": round(float(predict(model, np.stack(features)).mean()), 2),
        "segments": len(features),
        "method": "L2-ARCTIC vowel-duration variability estimate",
    }

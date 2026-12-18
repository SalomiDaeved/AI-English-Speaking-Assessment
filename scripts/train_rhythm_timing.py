"""Fit vowel-duration nPVI from the scripted L2-ARCTIC manual splits."""
import argparse
import io
import json
import re
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as parquet
import soundfile as sf
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from services.audio.app.rhythm_timing import MAX_SAMPLES, RATE, acoustic_features, predict

VOWELS = set("AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW".split())


def vowel_npvi(phones):
    vowels = sorted(
        (p["start"], p["end"]) for p in phones
        if re.sub(r"[012]$", "", p["phoneme"].upper()) in VOWELS and p["end"] > p["start"]
    )
    if len(vowels) < 4:
        return None
    durations = np.array([end - start for start, end in vowels])
    return float(200 * np.mean(np.abs(np.diff(durations)) / (durations[1:] + durations[:-1])))


def read_split(path):
    features, targets, speakers = [], [], set()
    source = parquet.ParquetFile(path)
    for batch in source.iter_batches(batch_size=32, columns=["audio", "speaker_id", "phonemes"]):
        for row in batch.to_pylist():
            speakers.add(row["speaker_id"])
            target = vowel_npvi(row["phonemes"])
            if target is None:
                continue
            audio, rate = sf.read(io.BytesIO(row["audio"]["bytes"]), dtype="float32", always_2d=True)
            if rate != RATE or len(audio) > MAX_SAMPLES:
                continue
            acoustic = acoustic_features(audio.mean(axis=1))
            if acoustic is not None:
                features.append(acoustic)
                targets.append(target)
    return np.stack(features), np.asarray(targets), speakers


def train(directory, output):
    splits = {name: read_split(directory / f"{name}.parquet") for name in ("train", "validation", "test")}
    train_x, train_y, train_speakers = splits["train"]
    val_x, val_y, val_speakers = splits["validation"]
    test_x, test_y, test_speakers = splits["test"]
    if (train_speakers & val_speakers or train_speakers & test_speakers or val_speakers & test_speakers):
        raise ValueError("Dataset speakers overlap across splits")
    scaler = StandardScaler().fit(train_x)
    candidates = []
    for alpha in (.1, 1, 10, 100, 1000):
        fit = Ridge(alpha=alpha).fit(scaler.transform(train_x), train_y)
        model = {
            "target": "vowel_duration_npvi_v1",
            "dataset": "chikingsley/l2-arctic-manual-v5.0-16k",
            "source_license": "CC BY-NC 4.0",
            "alpha": alpha,
            "mean": scaler.mean_.tolist(),
            "scale": scaler.scale_.tolist(),
            "coefficients": fit.coef_.tolist(),
            "intercept": float(fit.intercept_),
        }
        candidates.append((float(np.mean(np.abs(predict(model, val_x) - val_y))), model))
    validation_mae, best = min(candidates, key=lambda candidate: candidate[0])
    predicted = predict(best, test_x)
    errors = predicted - test_y
    best["evaluation"] = {
        "rows": {name: len(data[1]) for name, data in splits.items()},
        "speakers": {name: len(data[2]) for name, data in splits.items()},
        "validation_mae": validation_mae,
        "test_mae": float(np.mean(np.abs(errors))),
        "test_rmse": float(np.sqrt(np.mean(errors ** 2))),
        "test_pearson": float(np.corrcoef(predicted, test_y)[0, 1]),
        "test_baseline_mae": float(np.mean(np.abs(np.median(train_y) - test_y))),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(best, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(best["evaluation"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    train(args.dataset, args.output)

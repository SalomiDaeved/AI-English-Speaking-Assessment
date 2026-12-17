"""Train the rhythm CNN on a consented, participant-disjoint manifest."""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from tensorflow import keras

from evaluate_human_ratings import scores

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from services.audio.app.regularity import FRAMES, windows
from shared.audio import convert_to_wav, load_wav


def train(manifest, destination, epochs):
    groups = {"train": [], "validation": [], "test": []}
    participants = {}
    files = set()
    with manifest.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            split = row["split"].strip()
            person = row["participant_id"].strip()
            if split not in groups or not person or participants.setdefault(person, split) != split:
                raise ValueError("Each participant must belong to exactly one valid split")
            path = (manifest.parent / row["recording"]).resolve()
            if path in files:
                raise ValueError(f"Duplicate recording: {path.name}")
            files.add(path)
            score = float(row["rhythm_regularity"])
            if not 0 <= score <= 100:
                raise ValueError("Rhythm ratings must be between 0 and 100")
            wav = convert_to_wav(path.read_bytes(), path.suffix.lower())
            audio, _ = load_wav(wav)
            sequence = list(windows(audio))
            if not sequence:
                raise ValueError(f"At least two seconds of audio required: {path.name}")
            groups[split].append((sequence, score))
    if any(not group for group in groups.values()):
        raise ValueError("Populate train, validation and test with different consenting participants")

    def tensors(group):
        x, y, weights = [], [], []
        for sequence, rating in group:
            x.extend(sequence)
            y.extend([rating / 100] * len(sequence))
            weights.extend([1 / len(sequence)] * len(sequence))
        return np.stack(x), np.array(y), np.array(weights)

    keras.utils.set_random_seed(17)
    model = keras.Sequential([
        keras.layers.Input((FRAMES, 3)),
        keras.layers.Conv1D(24, 11, strides=2, activation="relu"),
        keras.layers.MaxPooling1D(4),
        keras.layers.Conv1D(32, 15, activation="relu"),
        keras.layers.GlobalAveragePooling1D(),
        keras.layers.Dense(16, activation="relu"),
        keras.layers.Dense(1, activation="sigmoid"),
    ])
    model.compile(optimizer="adam", loss="mse")
    x, y, weights = tensors(groups["train"])
    model.fit(x, y, sample_weight=weights, validation_data=tensors(groups["validation"]),
              epochs=epochs, callbacks=[keras.callbacks.EarlyStopping(patience=8, restore_best_weights=True)])
    results = []
    for sequence, rated in groups["test"]:
        predicted = float(model.predict(np.stack(sequence), verbose=0).mean() * 100)
        results.append({"predicted": predicted, "human": rated})
    metrics = scores(results, "predicted", "human")
    destination.parent.mkdir(parents=True, exist_ok=True)
    model.save(destination)
    destination.with_suffix(".evaluation.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--epochs", type=int, default=50)
    args = parser.parse_args()
    train(args.manifest, args.model, args.epochs)

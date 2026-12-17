import math

DEFAULT_WEIGHTS = {
    "filler": .25, "pause": .25, "duration": .10, "rhythm_proxy": .20, "eye_gaze_proxy": .20,
}


def validate_weights(weights):
    if (weights.keys() != DEFAULT_WEIGHTS.keys()
            or any(not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0
                   for value in weights.values())
            or not math.isclose(sum(weights.values()), 1, abs_tol=1e-6)
            or sum(weights[key] for key in tuple(DEFAULT_WEIGHTS)[:3]) <= 0):
        raise ValueError("Expected five nonnegative confidence weights totaling 1, including audio baseline weight")
    return weights

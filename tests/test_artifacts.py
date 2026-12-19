import json, pathlib, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
def test_rhythm_model_is_real_keras_archive():
    f=ROOT/"models/rhythm/best_rhythm_cnn.keras"
    assert f.exists() and zipfile.is_zipfile(f)
    with zipfile.ZipFile(f) as z:
        assert "config.json" in z.namelist()
def test_preprocessing_is_complete():
    cfg=json.loads((ROOT/"models/rhythm/preprocessing.json").read_text())
    assert cfg["n_valid"]==5000
    assert cfg["n_frames"]==128
    assert len(cfg["features"])==6
    assert len(cfg["scaler_mean"])==len(cfg["scaler_std"])==6

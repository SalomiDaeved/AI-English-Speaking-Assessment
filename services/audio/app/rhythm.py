"""Exact feature extraction from supplied Colab notebook (6 x 128)."""
import os, json
from pathlib import Path
from functools import lru_cache
import numpy as np
import librosa
from shared.audio import load_wav
from app.regularity import regularity_score
from app.rhythm_timing import estimate_timing
BASE = Path(os.getenv("RHYTHM_MODEL_DIR", Path(__file__).resolve().parents[3] / "models" / "rhythm"))
@lru_cache(maxsize=1)
def artifacts():
    from tensorflow.keras.models import load_model
    cfg=json.loads((BASE/"preprocessing.json").read_text())
    return load_model(BASE/"best_rhythm_cnn.keras",compile=False),cfg

def make_features(waveform,sr,cfg):
    y=np.asarray(waveform,dtype=np.float32)
    if y.ndim>1:y=y.mean(axis=-1)
    sample_rate=cfg["sample_rate"]
    if sr!=sample_rate:y=librosa.resample(y,orig_sr=sr,target_sr=sample_rate)
    if len(y)<512 or not np.isfinite(y).all():raise ValueError("Invalid/short audio")
    y=np.clip(y,-1.0,1.0)
    n_fft=cfg["n_fft"];hop=cfg["hop_length"]
    S=np.abs(librosa.stft(y,n_fft=n_fft,hop_length=hop))
    rms=librosa.feature.rms(S=S,frame_length=n_fft)[0]
    zcr=librosa.feature.zero_crossing_rate(y,frame_length=n_fft,hop_length=hop)[0]
    cent=librosa.feature.spectral_centroid(S=S,sr=sample_rate)[0]/(sample_rate/2)
    band=librosa.feature.spectral_bandwidth(S=S,sr=sample_rate)[0]/(sample_rate/2)
    norm_S=S/(np.sum(S,axis=0,keepdims=True)+1e-7)
    flux=np.maximum(0,np.diff(norm_S,axis=1,prepend=norm_S[:,:1])).sum(axis=0)
    onset=librosa.onset.onset_strength(S=librosa.power_to_db(S**2+1e-8),sr=sample_rate,hop_length=hop)
    channels=[np.log1p(1000*rms),zcr,cent,band,flux,onset]
    t=np.linspace(0,1,cfg["n_frames"])
    return np.stack([np.interp(t,np.linspace(0,1,len(f)),f) for f in channels],axis=-1).astype("float32")

def rhythm_score(data:bytes):
    y,sr=load_wav(data)
    timing = estimate_timing(y)
    regularity = regularity_score(y)
    if regularity is not None:
        if timing is not None:
            regularity["timing"] = timing
        return regularity
    model,cfg=artifacts()
    # Source clips were ~2–20s. Aggregate 12-second windows, no retraining.
    windows=[]; window_size=12*sr
    for i in range(0,len(y),window_size):
        seg=y[i:i+window_size]
        if len(seg)<int(1.0*sr):continue
        windows.append(make_features(seg,sr,cfg))
    if not windows:raise ValueError("Recording too short")
    x=np.stack(windows)
    mu=np.asarray(cfg["scaler_mean"],dtype="float32").reshape(1,1,-1)
    sigma=np.asarray(cfg["scaler_std"],dtype="float32").reshape(1,1,-1)
    x=np.clip((x-mu)/sigma,-cfg["clip_scaled_features"],cfg["clip_scaled_features"])
    pred=np.clip(model.predict(x,verbose=0).reshape(-1)*cfg["score_multiplier"],0,100)
    result = {"score":round(float(pred.mean()),2),"segment_scores":[round(float(v),2) for v in pred],"model":"supplied 1D-CNN (5000 recordings)","score_type":"human-rated fluency/prosody proxy (NOT direct rhythm or confidence)","aggregation":"mean of 12-second windows; not yet externally validated"}
    if timing is not None:
        result["timing"] = timing
    return result

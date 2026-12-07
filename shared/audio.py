import subprocess, tempfile
from pathlib import Path
import numpy as np
import soundfile as sf
import librosa

def convert_to_wav(data:bytes, suffix:str=".wav") -> bytes:
    if len(data)>30*1024*1024:
        raise ValueError("Max file size is 30 MiB")
    with tempfile.TemporaryDirectory() as d:
        source=Path(d)/("input"+suffix); out=Path(d)/"output.wav"
        source.write_bytes(data)
        cmd=["ffmpeg","-hide_banner","-nostdin","-loglevel","error","-y","-i",str(source),"-vn","-ac","1","-ar","16000","-c:a","pcm_s16le",str(out)]
        p=subprocess.run(cmd, capture_output=True,text=True,timeout=120)
        if p.returncode or not out.exists():
            raise ValueError("Unable to decode media: "+p.stderr[-300:])
        wave,sr=sf.read(str(out),dtype="float32")
        duration=len(wave)/sr
        if not (0.5<=duration<=190):
            raise ValueError("Recording must be 0.5–190 seconds")
        return out.read_bytes()

def load_wav(data:bytes):
    import io
    y,sr=sf.read(io.BytesIO(data),dtype="float32")
    if y.ndim>1:y=y.mean(axis=1)
    if sr!=16000:y=librosa.resample(y,orig_sr=sr,target_sr=16000)
    return y,16000

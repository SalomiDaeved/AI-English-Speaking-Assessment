import os,re
from functools import lru_cache
from pathlib import Path
from shared.audio import load_wav
FILLERS={"uh","um","umm","erm","er","ah","hmm"}


def whisper_download_dir() -> Path:
    project_root = Path(__file__).resolve().parents[3]
    configured = os.getenv("WHISPER_DOWNLOAD_DIR", "").strip()
    # Migrate the previous container mount while retaining custom Windows paths.
    if not configured or configured.replace("\\", "/").rstrip("/") == "/models/whisper":
        configured = "models/whisper"
    return project_root / configured


@lru_cache(maxsize=1)
def whisper():
    from faster_whisper import WhisperModel
    return WhisperModel(
        os.getenv("WHISPER_MODEL", "small.en"), device="cpu", compute_type="int8",
        download_root=str(whisper_download_dir()),
    )

def analyze(data:bytes):
    y,sr=load_wav(data)
    duration=len(y)/sr
    segments,info=whisper().transcribe(y,language="en",beam_size=3,word_timestamps=True,vad_filter=True,condition_on_previous_text=False)
    segments=list(segments)
    words=[{"word":w.word.strip(),"start":round(w.start,3),"end":round(w.end,3)} for seg in segments for w in (seg.words or [])]
    transcript=" ".join(s.text.strip() for s in segments).strip()
    filler=[w for w in words if re.sub(r"[^a-z]","",w["word"].lower()) in FILLERS]
    pauses=[round(words[i]["start"]-words[i-1]["end"],3) for i in range(1,len(words)) if words[i]["start"]-words[i-1]["end"]>=0.5]
    speech_duration=sum(max(0,w["end"]-w["start"]) for w in words)
    per_min=max(duration/60,1e-4)
    return {"transcript":transcript,"words":words,"filler_count":len(filler),"filler_rate_per_minute":round(len(filler)/per_min,2),"pause_count":len(pauses),"pauses_seconds":pauses,"pause_rate_per_minute":round(len(pauses)/per_min,2),"recording_duration_seconds":round(duration,2),"speech_word_span_seconds":round(speech_duration,2),"word_count":len(words),"words_per_minute":round(len(words)/per_min,2),"note":"ASR timestamps and filler detection are estimates; silent pauses >= 0.5s"}

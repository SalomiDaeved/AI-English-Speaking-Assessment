import io
import math
import wave
from shared.audio import convert_to_wav, load_wav


def test_ffmpeg_normalizes_audio_to_mono_16k():
    # Synthetic audio only; no participant recordings are checked into git.
    frames=bytes(0 for _ in range(3*8000*2))
    out=io.BytesIO()
    with wave.open(out,'wb') as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(8000)
        writer.writeframes(frames)
    converted=convert_to_wav(out.getvalue(),'.wav')
    y,sr=load_wav(converted)
    assert sr==16000
    assert abs(len(y)/sr-3)<.01

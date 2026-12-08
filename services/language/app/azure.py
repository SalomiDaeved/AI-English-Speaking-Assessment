"""Unscripted Azure pronunciation assessment of an entire recording.

For 1–3 minute recordings the Speech SDK's continuous recognition mode is
needed; recognize_once does not guarantee processing the whole utterance.
Scores are duration-weighted across recognized phrases as a research prototype.
"""
import json
import os
import re
import threading
from contextlib import closing
from io import BytesIO

import soundfile as sf
from fastapi import HTTPException
from shared.audio import load_wav


def reference_completeness(reference_text: str, recognized_text: str) -> float:
    """Percentage of reference words recognized in order across all segments."""
    reference = re.findall(r"\w+(?:'\w+)?", reference_text.casefold())
    recognized = re.findall(r"\w+(?:'\w+)?", recognized_text.casefold())
    if not reference:
        raise HTTPException(422, "Scripted assessment requires reference words")
    previous = [0] * (len(reference) + 1)
    for word in recognized:
        current = [0]
        for index, target in enumerate(reference, 1):
            current.append(previous[index - 1] + 1 if word == target else max(previous[index], current[-1]))
        previous = current
    return round(100 * previous[-1] / len(reference), 2)


def pronunciation(data: bytes, reference_text: str = ""):
    key = os.getenv("AZURE_SPEECH_KEY", "")
    region = os.getenv("AZURE_SPEECH_REGION", "")
    if not key or not region:
        raise HTTPException(503, "Azure Speech not configured. Set AZURE_SPEECH_KEY and AZURE_SPEECH_REGION")

    import azure.cognitiveservices.speech as speechsdk

    audio, sr = load_wav(data)
    duration = len(audio) / sr
    if duration < 1:
        raise HTTPException(422, "Pronunciation assessment needs at least 1 second of speech")
    stop_event = threading.Event()
    segments = []
    errors = []

    pcm = BytesIO()
    sf.write(pcm, audio, sr, format="RAW", subtype="PCM_16", endian="LITTLE")
    stream_format = speechsdk.audio.AudioStreamFormat(samples_per_second=sr, bits_per_sample=16, channels=1)
    with closing(speechsdk.audio.PushAudioInputStream(stream_format=stream_format)) as stream:
        cfg = speechsdk.SpeechConfig(subscription=key, region=region)
        cfg.speech_recognition_language = "en-US"
        audio_cfg = speechsdk.audio.AudioConfig(stream=stream)
        recognizer = speechsdk.SpeechRecognizer(speech_config=cfg, audio_config=audio_cfg)
        assessment = speechsdk.PronunciationAssessmentConfig(
            reference_text=reference_text,
            grading_system=speechsdk.PronunciationAssessmentGradingSystem.HundredMark,
            granularity=speechsdk.PronunciationAssessmentGranularity.Phoneme,
            enable_miscue=False,
        )
        assessment.enable_prosody_assessment()
        assessment.apply_to(recognizer)

        def on_recognized(event):
            result = event.result
            if result.reason != speechsdk.ResultReason.RecognizedSpeech:
                return
            try:
                payload = json.loads(result.properties.get(speechsdk.PropertyId.SpeechServiceResponse_JsonResult) or "{}")
                best = (payload.get("NBest") or [{}])[0]
                marks = best.get("PronunciationAssessment") or {}
                if marks:
                    # Azure Duration is in 100 ns units; fallback to even weighting.
                    seconds = max(float(payload.get("Duration", 0)) / 10_000_000, 0.01)
                    segments.append({"seconds": seconds, "scores": marks, "text": result.text})
            except (ValueError, KeyError, TypeError) as exc:
                errors.append(f"Pronunciation event could not be decoded: {type(exc).__name__}")

        def on_stopped(event):
            stop_event.set()

        def on_canceled(event):
            errors.append(str(event.error_details or event.reason)[:250])
            stop_event.set()

        recognizer.recognized.connect(on_recognized)
        recognizer.session_stopped.connect(on_stopped)
        recognizer.canceled.connect(on_canceled)
        try:
            recognizer.start_continuous_recognition_async().get()
            stream.write(pcm.getvalue())
            stream.close()
            finished = stop_event.wait(timeout=min(240, duration + 45))
            if not finished:
                errors.append("Recognition timed out before the audio session finished")
        finally:
            recognizer.stop_continuous_recognition_async().get()

    if not segments:
        raise HTTPException(502, "Azure did not return usable pronunciation results. " + "; ".join(errors[:2]))

    keys = ["AccuracyScore", "FluencyScore", "ProsodyScore", "PronScore"]
    scores = {}
    for key_name in keys:
        available = [(segment["scores"][key_name], segment["seconds"]) for segment in segments if isinstance(segment["scores"].get(key_name), (int, float))]
        if available:
            scores[key_name] = round(sum(value * weight for value, weight in available) / sum(weight for _, weight in available), 2)

    recognized_text = " ".join(segment["text"] for segment in segments).strip()
    if reference_text:
        scores["CompletenessScore"] = reference_completeness(reference_text, recognized_text)
    return {
        "provider": "Microsoft Azure Pronunciation Assessment",
        "scores": scores,
        "segments_count": len(segments),
        "mode": "scripted continuous" if reference_text else "unscripted continuous",
        "recognized_text": recognized_text,
        "warnings": errors,
        "note": ("Completeness is ordered reference-word coverage across Azure segments."
                 if reference_text else "Add a reference passage to measure scripted completeness."),
    }

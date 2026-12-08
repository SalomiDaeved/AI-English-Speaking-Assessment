def speaking_skills(grammar,pronunciation):
    g=grammar.get("score") if isinstance(grammar,dict) else None
    p=pronunciation.get("scores",{}).get("PronScore") if isinstance(pronunciation,dict) else None
    available=[(g,.35),(p,.65)]
    present=[(v,w) for v,w in available if isinstance(v,(int,float))]
    return {"score":round(sum(v*w for v,w in present)/sum(w for _,w in present),2) if present else None,"complete":len(present)==2,"weights":{"grammar":.35,"pronunciation":.65},"method":"illustrative weighted fusion, not human-calibrated"}
def suggestions(audio=None, rhythm=None, gaze=None, grammar=None, pronunciation=None):
    strengths = []
    improvements = []
    if audio:
        filler_rate = audio.get("filler_rate_per_minute")
        if filler_rate is not None:
            if filler_rate >= 3:
                improvements.append("Practice a deliberate silent pause instead of filler words.")
            else:
                strengths.append("Filler-word frequency is relatively low in this sample.")
        pause_rate = audio.get("pause_rate_per_minute")
        if pause_rate is not None:
            if pause_rate >= 6:
                improvements.append("Practice linking short phrases to reduce frequent long pauses.")
            else:
                strengths.append("Long pauses are relatively infrequent in this sample.")
    if rhythm and rhythm.get("score") is not None:
        if rhythm["score"] < 65:
            improvements.append("Practice consistent phrase timing and word stress to improve the speech rhythm indicator used in confidence scoring.")
        else:
            strengths.append("Your speech rhythm indicator contributes positively to the confidence estimate.")
    if gaze and gaze.get("eye_contact_ratio") is not None:
        if gaze["eye_contact_ratio"] < .45:
            improvements.append("Position your camera near eye level and practise looking toward it while speaking.")
        else:
            strengths.append("You look toward the camera relatively consistently in the sampled video frames.")
    if grammar and grammar.get("issue_count") is not None:
        if grammar["issue_count"] > 0:
            improvements.append("Review the grammar issues listed in the transcript analysis.")
        elif grammar.get("score") is not None:
            strengths.append("The grammar check found no issues in the transcribed speech.")
    pronunciation_scores = (pronunciation or {}).get("scores") or {}
    for key, strength, practice in (
        ("AccuracyScore", "Pronunciation accuracy is relatively high in this recording.",
         "Practice pronunciation of challenging sounds using model examples."),
        ("FluencyScore", "The pronunciation assessment indicates relatively fluent speech.",
         "Practise short sentences at a steady pace, then link them into longer phrases."),
        ("ProsodyScore", "The pronunciation assessment indicates relatively strong stress and intonation.",
         "Practise sentence stress and intonation by listening to a phrase and repeating it aloud."),
    ):
        score = pronunciation_scores.get(key)
        if score is not None:
            if score < 65:
                improvements.append(practice)
            elif score >= 80:
                strengths.append(strength)
    return {
        "strengths": strengths,
        "improvements": improvements,
        "method": "rules derived from observed proxy features; not clinical or certified feedback",
    }

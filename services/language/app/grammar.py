import os,httpx
from fastapi import HTTPException
async def check_grammar(text:str):
    if not text.strip():return {"score":None,"issues":[],"error":"No transcript","provider":"LanguageTool"}
    endpoint=os.getenv("LANGUAGETOOL_URL","http://127.0.0.1:8010/v2/check")
    headers={}
    if os.getenv("LANGUAGETOOL_API_KEY"):headers["Authorization"]="Bearer "+os.environ["LANGUAGETOOL_API_KEY"]
    try:
        async with httpx.AsyncClient(timeout=40) as client:
            r=await client.post(endpoint,data={"text":text[:15000],"language":"en-US"},headers=headers)
            r.raise_for_status();raw=r.json()
    except (httpx.HTTPError,ValueError) as e:
        raise HTTPException(503,"LanguageTool unavailable: "+str(e)[:180])
    matches=raw.get("matches",[])
    issues=[{"message":m.get("message"),"offset":m.get("offset"),"length":m.get("length"),"rule_id":m.get("rule",{}).get("id"),"suggestions":[r.get("value") for r in m.get("replacements",[])[:3]]} for m in matches]
    n=max(len(text.split()),1)
    # A simple transparent proxy; not an established grammar proficiency measure.
    score=max(0,100-100*len(matches)/n)
    return {"score":round(score,2),"issues":issues,"issue_count":len(issues),"provider":"LanguageTool","score_method":"heuristic: 100*(1-issues/words), capped 0–100; affected by ASR errors"}

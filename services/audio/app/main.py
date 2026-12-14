from fastapi import FastAPI, UploadFile, File, Depends, HTTPException
from shared.security import internal_only
from app.rhythm import rhythm_score
from app.speech import analyze
app=FastAPI(title="Member 1 — Audio & Rhythm",version="1.0")
@app.get("/health")
def health():return {"ok":True,"service":"audio"}
@app.post("/internal/analyze",dependencies=[Depends(internal_only)])
async def analyze_audio(file:UploadFile=File(...)):
    try:
        data=await file.read()
        return {"audio":analyze(data),"rhythm":rhythm_score(data)}
    except (ValueError,FileNotFoundError) as e:
        raise HTTPException(422,str(e))
@app.post("/internal/rhythm",dependencies=[Depends(internal_only)])
async def rhythm(file:UploadFile=File(...)):
    try:return rhythm_score(await file.read())
    except (ValueError,FileNotFoundError) as e:raise HTTPException(422,str(e))

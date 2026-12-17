from fastapi import FastAPI,UploadFile,File,Depends,HTTPException
from pydantic import BaseModel
from typing import Any
from shared.security import internal_only
from app.gaze import gaze_analysis
from app.fusion import confidence
app=FastAPI(title="Member 2 — Visual & Confidence",version="1.0")
class FusionRequest(BaseModel):
    audio:dict[str,Any];rhythm:dict[str,Any];gaze:dict[str,Any]|None=None
@app.get("/health")
def health():return {"ok":True,"service":"visual"}
@app.post("/internal/gaze",dependencies=[Depends(internal_only)])
async def gaze(file:UploadFile=File(...)):
    try:return gaze_analysis(await file.read())
    except (ValueError,FileNotFoundError) as e:raise HTTPException(422,str(e))
@app.post("/internal/confidence",dependencies=[Depends(internal_only)])
def fusion(payload:FusionRequest):return confidence(payload.audio,payload.rhythm,payload.gaze)

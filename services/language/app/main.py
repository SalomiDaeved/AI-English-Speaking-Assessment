from fastapi import FastAPI,Depends,UploadFile,File,Form
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel
from typing import Any
from shared.security import internal_only
from app.grammar import check_grammar
from app.azure import pronunciation
from app.scoring import speaking_skills,suggestions
app=FastAPI(title="Member 3 — Grammar, Pronunciation & Feedback",version="1.0")
class LanguageRequest(BaseModel):transcript:str
class FusionRequest(BaseModel):grammar:dict[str,Any]|None=None;pronunciation:dict[str,Any]|None=None
class FeedbackRequest(BaseModel):audio:dict[str,Any]|None=None;rhythm:dict[str,Any]|None=None;gaze:dict[str,Any]|None=None;grammar:dict[str,Any]|None=None;pronunciation:dict[str,Any]|None=None
@app.get("/health")
def health():return {"ok":True,"service":"language"}
@app.post("/internal/grammar",dependencies=[Depends(internal_only)])
async def grammar(payload:LanguageRequest):return await check_grammar(payload.transcript)
@app.post("/internal/pronunciation",dependencies=[Depends(internal_only)])
async def pronounce(file: UploadFile = File(...), reference_text: str = Form(default="", max_length=4000)):
    return await run_in_threadpool(pronunciation, await file.read(), reference_text.strip())
@app.post("/internal/skills",dependencies=[Depends(internal_only)])
def skill(payload:FusionRequest):return speaking_skills(payload.grammar,payload.pronunciation)
@app.post("/internal/feedback",dependencies=[Depends(internal_only)])
def feedback(payload:FeedbackRequest):return suggestions(**payload.model_dump())

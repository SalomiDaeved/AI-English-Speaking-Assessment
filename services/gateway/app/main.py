"""Public API gateway. Internal services listen on loopback by default."""
import asyncio
import datetime as dt
import logging
import os
import uuid
from contextlib import asynccontextmanager
from functools import lru_cache

import certifi
import httpx
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from gridfs.errors import NoFile
from pymongo import DESCENDING, MongoClient
from pymongo.errors import PyMongoError

from shared.audio import convert_to_wav
from app import recordings, research

AUTH = os.getenv("AUTH_URL", "http://127.0.0.1:8001")
AUDIO = os.getenv("AUDIO_URL", "http://127.0.0.1:8002")
VISUAL = os.getenv("VISUAL_URL", "http://127.0.0.1:8003")
LANGUAGE = os.getenv("LANGUAGE_URL", "http://127.0.0.1:8004")
INTERNAL_KEY = os.getenv("INTERNAL_API_KEY", "")
DATABASE_NAME = os.getenv("MONGODB_DATABASE", "multimodal_speaking")
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
ALLOWED_SUFFIXES = recordings.MEDIA_TYPES.keys()
VIDEO_SUFFIXES = {".mp4", ".webm", ".mov"}


@lru_cache(maxsize=1)
def client():
    uri = os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017")
    kwargs = {"serverSelectionTimeoutMS": 10000}
    if uri.startswith("mongodb+srv://"):
        kwargs["tlsCAFile"] = certifi.where()
    return MongoClient(uri, **kwargs)


def reports_collection():
    return client()[DATABASE_NAME]["reports"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    if len(INTERNAL_KEY) < 32:
        raise RuntimeError("Set a strong INTERNAL_API_KEY (at least 32 characters) in .env")
    research.encryption()
    client().admin.command("ping")
    reports_collection().create_index([("user_id", 1), ("created_at", DESCENDING)])
    reports_collection().create_index("id", unique=True)
    yield
    client().close()


app = FastAPI(title="Speaking Insight | API Gateway", version="1.1.0", lifespan=lifespan)


async def authenticate(authorization: str = Header(default="")):
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Bearer token required")
    try:
        async with httpx.AsyncClient(timeout=15) as session:
            response = await session.get(
                f"{AUTH}/api/v1/internal/introspect",
                headers={"Authorization": authorization, "X-Internal-Key": INTERNAL_KEY},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Authentication service unavailable") from exc
    if response.status_code != 200:
        raise HTTPException(401, "Invalid, expired or disabled user token")
    return response.json()


async def invoke(method: str, url: str, **kwargs):
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(240, connect=10)) as session:
            response = await session.request(method, url, headers={"X-Internal-Key": INTERNAL_KEY}, **kwargs)
    except httpx.HTTPError as exc:
        raise HTTPException(503, f"Service connection failed: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text[:300])
        except ValueError:
            detail = response.text[:300]
        raise HTTPException(response.status_code, detail)
    return response.json()


async def safe_invoke(component: str, url: str, **kwargs):
    try:
        return await invoke("POST", url, **kwargs), None
    except HTTPException as exc:
        return None, {"component": component, "status": exc.status_code, "detail": str(exc.detail)[:240]}


@app.get("/health", tags=["System"])
def health():
    return {"status": "ok", "gateway": True, "version": "1.1.0"}


@app.get("/api/v1/system/status", tags=["System"])
async def system_status(user: dict = Depends(authenticate)):
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator access required")
    services = {"auth": AUTH, "audio": AUDIO, "visual": VISUAL, "language": LANGUAGE}

    async def check(name, url):
        try:
            async with httpx.AsyncClient(timeout=4) as session:
                path = "/api/v1/health" if name == "auth" else "/health"
                response = await session.get(url + path)
            return name, "online" if response.status_code == 200 else "unavailable"
        except httpx.HTTPError:
            return name, "unavailable"

    result = await asyncio.gather(*(check(name, url) for name, url in services.items()))
    return {"services": dict(result), "note": "Online means HTTP is responding, not that all external AI integrations are configured."}


@app.get("/api/v1/research/options")
def research_options(user: dict = Depends(authenticate)):
    return {"recording_retention": research.encryption() is not None}


@app.api_route("/api/v1/auth/{path:path}", methods=["GET", "POST"], tags=["Authentication"])
@app.api_route("/api/v1/users", methods=["GET"], tags=["Administration"])
@app.api_route("/api/v1/users/{path:path}", methods=["PATCH"], tags=["Administration"])
async def auth_proxy(request: Request, path: str = ""):
    full = request.url.path
    allowed = {"/api/v1/auth/register", "/api/v1/auth/login", "/api/v1/auth/me", "/api/v1/users"}
    if full not in allowed and not (full.startswith("/api/v1/users/") and full.endswith(("/role", "/status"))):
        raise HTTPException(404, "Unknown endpoint")
    body = await request.body()
    try:
        async with httpx.AsyncClient(timeout=30) as session:
            response = await session.request(
                request.method, AUTH + full,
                params=request.query_params,
                content=body,
                headers={k: v for k, v in request.headers.items() if k.lower() in {"authorization", "content-type"}},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Authentication service unavailable") from exc
    return Response(response.content, status_code=response.status_code,
                    media_type=response.headers.get("content-type", "application/json"))


@app.post("/api/v1/analyze", tags=["Analysis & reports"])
async def analyze(request: Request, file: UploadFile = File(...), consent: bool = Form(...),
                  reference_text: str = Form(default="", max_length=4000),
                  research_consent: bool = Form(default=False), user: dict = Depends(authenticate)):
    if user["role"] != "user":
        raise HTTPException(403, "Only learner accounts can submit new analyses.")
    if not consent:
        raise HTTPException(400, "Informed consent is required for recording analysis")
    cipher = research.encryption() if research_consent else None
    if research_consent and cipher is None:
        raise HTTPException(503, "Research recording retention is unavailable")
    filename = (file.filename or "recording").split("/")[-1].split("\\")[-1]
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, "Supported formats: wav, mp3, m4a, mp4, webm, mov")
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Recording must be smaller than 30 MiB")
    if not raw:
        raise HTTPException(422, "Recording is empty")
    is_video = suffix in VIDEO_SUFFIXES and not (
        suffix == ".webm" and (file.content_type or "").startswith("audio/")
    )
    try:
        wav = await asyncio.to_thread(convert_to_wav, raw, suffix)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    data = {name: None for name in ("audio", "rhythm", "gaze", "confidence", "grammar", "pronunciation", "speaking_skills", "feedback")}
    errors = []

    part, error = await safe_invoke("audio", AUDIO + "/internal/analyze", files={"file": ("recording.wav", wav, "audio/wav")})
    if error:
        errors.append(error)
    elif isinstance(part, dict):
        data["audio"] = part.get("audio")
        data["rhythm"] = part.get("rhythm")

    if is_video:
        data["gaze"], error = await safe_invoke("visual", VISUAL + "/internal/gaze", files={"file": ("recording" + suffix, raw, "application/octet-stream")})
        if error:
            errors.append(error)

    if data["audio"] and data["rhythm"]:
        data["confidence"], error = await safe_invoke(
            "visual", VISUAL + "/internal/confidence",
            json={"audio": data["audio"], "rhythm": data["rhythm"], "gaze": data["gaze"]},
        )
        if error:
            errors.append(error)

    if data["audio"]:
        data["grammar"], error = await safe_invoke("language", LANGUAGE + "/internal/grammar",
                                                   json={"transcript": data["audio"].get("transcript", "")})
        if error:
            errors.append(error)

    if await request.is_disconnected():
        raise HTTPException(499, "Analysis canceled")
    data["pronunciation"], error = await safe_invoke("language", LANGUAGE + "/internal/pronunciation",
                                                    files={"file": ("recording.wav", wav, "audio/wav")},
                                                    data={"reference_text": reference_text.strip()})
    if error:
        errors.append(error)

    data["speaking_skills"], error = await safe_invoke("language", LANGUAGE + "/internal/skills",
                                                     json={"grammar": data["grammar"], "pronunciation": data["pronunciation"]})
    if error:
        errors.append(error)

    data["feedback"], error = await safe_invoke("language", LANGUAGE + "/internal/feedback",
                                              json={k: data[k] for k in ("audio", "rhythm", "gaze", "grammar", "pronunciation")})
    if error:
        errors.append(error)

    complete = bool(
        not errors and data["confidence"] and data["confidence"].get("complete_multimodal")
        and data["speaking_skills"] and data["speaking_skills"].get("complete")
        and not (data["pronunciation"] or {}).get("warnings")
    )
    report = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "filename": filename,
        "consent": {"accepted_at": dt.datetime.now(dt.timezone.utc).isoformat(), "purpose": "speech analysis and recording and report storage"},
        "research_recording": research_consent,
        "media_type": "video" if is_video else "audio",
        "status": "complete" if complete else "partial",
        "errors": errors,
        "data": data,
        "caveat": "Research prototype: fluency/rhythm proxy, gaze and confidence heuristics require human-rating validation.",
    }
    if await request.is_disconnected():
        raise HTTPException(499, "Analysis canceled")
    try:
        report["recording_path"] = await asyncio.to_thread(recordings.save, report["id"], suffix, raw)
        if cipher is not None:
            await asyncio.to_thread(research.store, client()[DATABASE_NAME], cipher, report["id"], raw)
        if await request.is_disconnected():
            raise HTTPException(499, "Analysis canceled")
        reports_collection().insert_one({**report})
    except (PyMongoError, OSError, HTTPException) as exc:
        try:
            await asyncio.to_thread(recordings.remove, report)
        except OSError:
            logging.getLogger(__name__).exception("Local recording cleanup failed for %s", report["id"])
        if cipher is not None and report.get("recording_path"):
            try:
                await asyncio.to_thread(research.withdraw, client()[DATABASE_NAME], report["id"])
            except PyMongoError:
                logging.getLogger(__name__).exception("Research recording cleanup failed for %s", report["id"])
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(503, "Unable to save the report and recording. Check storage and database connectivity.") from exc
    report.pop("recording_path", None)
    return report


def can_play_recording(report: dict, user: dict) -> bool:
    return report["user_id"] == user["id"] or (
        user["role"] == "admin" and report.get("research_recording") is True
    )


@app.get("/api/v1/reports", tags=["Analysis & reports"])
def list_reports(user: dict = Depends(authenticate), limit: int = Query(25, ge=1, le=100)):
    query = {} if user["role"] == "admin" else {"user_id": user["id"]}
    try:
        docs = list(reports_collection().find(query, {"_id": 0}).sort("created_at", -1).limit(limit))
    except PyMongoError as exc:
        raise HTTPException(503, "Unable to load reports") from exc
    return [
        {
            "id": doc["id"], "filename": doc["filename"], "created_at": doc["created_at"],
            "status": doc["status"], "media_type": doc.get("media_type", "unknown"),
            "user_id": doc["user_id"],
            "can_play_recording": can_play_recording(doc, user),
            "confidence_score": (doc.get("data", {}).get("confidence") or {}).get("score"),
            "speaking_skills_score": (doc.get("data", {}).get("speaking_skills") or {}).get("score"),
            "rhythm_score": (doc.get("data", {}).get("rhythm") or {}).get("score"),
            "error_count": len(doc.get("errors", [])),
        } for doc in docs
    ]


from pydantic import BaseModel, Field, ConfigDict


class ReportFeedback(BaseModel):
    model_config = ConfigDict(extra="forbid")
    clarity: int = Field(ge=1, le=5)
    usefulness: int = Field(ge=1, le=5)
    specificity: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=500)


@app.post("/api/v1/reports/{report_id}/feedback", tags=["Analysis & reports"])
def submit_report_feedback(report_id: str, payload: ReportFeedback, user: dict = Depends(authenticate)):
    # Only the author can rate how useful the feedback felt.
    query = {"id": report_id, "user_id": user["id"]}
    record = {**payload.model_dump(), "submitted_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    result = reports_collection().update_one(query, {"$set": {"user_feedback": record}})
    if not result.matched_count:
        raise HTTPException(404, "Own report not found")
    return {"saved": True, "user_feedback": record}


@app.get("/api/v1/reports/{report_id}", tags=["Analysis & reports"])
def get_report(report_id: str, user: dict = Depends(authenticate)):
    query = {"id": report_id}
    if user["role"] != "admin":
        query["user_id"] = user["id"]
    doc = reports_collection().find_one(query, {"_id": 0, "recording_path": 0})
    if not doc:
        raise HTTPException(404, "Report not found")
    return doc


@app.get("/api/v1/reports/{report_id}/recording", tags=["Analysis & reports"])
def get_recording(report_id: uuid.UUID, user: dict = Depends(authenticate)):
    query = {"id": str(report_id)}
    if user["role"] != "admin":
        query["user_id"] = user["id"]
    report = reports_collection().find_one(query, {
        "recording_path": 1, "id": 1, "media_type": 1, "user_id": 1, "research_recording": 1,
    })
    if not report:
        raise HTTPException(404, "Recording file not found.")
    if not can_play_recording(report, user):
        raise HTTPException(403, "The recording owner did not grant reviewer access.")
    path = recordings.resolve(report)
    if path is None or not path.is_file():
        raise HTTPException(404, "Recording file not found.")
    media_type = recordings.MEDIA_TYPES[path.suffix]
    if path.suffix == ".webm" and report.get("media_type") == "audio":
        media_type = "audio/webm"
    return FileResponse(path, media_type=media_type, headers={
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })


@app.delete("/api/v1/reports/{report_id}", tags=["Analysis & reports"])
def delete_report(report_id: str, user: dict = Depends(authenticate)):
    query = {"id": report_id}
    if user["role"] != "admin":
        query["user_id"] = user["id"]
    try:
        report = reports_collection().find_one(query, {"research_recording": 1, "recording_path": 1, "id": 1})
        if report:
            if report.get("research_recording"):
                research.withdraw(client()[DATABASE_NAME], report_id)
            recordings.remove(report)
        result = reports_collection().delete_one(query)
    except (PyMongoError, OSError) as exc:
        raise HTTPException(503, "Withdrawal could not be completed. Please retry.") from exc
    if not result.deleted_count:
        raise HTTPException(404, "Report not found")
    return {"deleted": True, "id": report_id}


@app.get("/api/v1/research/recordings/{report_id}")
def download_research_recording(report_id: uuid.UUID, user: dict = Depends(authenticate)):
    if user["role"] != "admin":
        raise HTTPException(403, "Research reviewer access required")
    identifier = str(report_id)
    report = reports_collection().find_one({"id": identifier, "research_recording": True})
    if not report:
        raise HTTPException(404, "Research recording not found")
    cipher = research.encryption()
    if cipher is None:
        raise HTTPException(503, "Research recording key is unavailable")
    try:
        recording = research.load(client()[DATABASE_NAME], cipher, identifier)
    except NoFile as exc:
        raise HTTPException(404, "Research recording not found") from exc
    suffix = os.path.splitext(report["filename"])[1].lower()
    return Response(recording, media_type="application/octet-stream", headers={
        "Content-Disposition": f'attachment; filename="{identifier}{suffix}"',
        "Cache-Control": "no-store",
    })

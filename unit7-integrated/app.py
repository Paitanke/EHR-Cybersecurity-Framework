"""Local, synthetic-data EHR integration prototype."""
import os, re, secrets, time
from pathlib import Path
from threading import Lock
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from core import EHR

DB = os.getenv("EHR_DB_PATH", "data/ehr.db")
TTL = int(os.getenv("EHR_SESSION_TTL", "900"))
SECURE = os.getenv("EHR_COOKIE_SECURE", "false").lower() == "true"
if not 1 <= TTL <= 86400:
    raise ValueError("Session TTL must be 1–86400 seconds")
Path(DB).parent.mkdir(parents=True, exist_ok=True)
ehr = EHR(DB)
app = FastAPI(title="EHR demo", docs_url=None, redoc_url=None, openapi_url=None)
sessions = {}
lock = Lock()
COOKIE = "ehr_session"

class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=256)

def require_client(request):
    if request.headers.get("X-EHR-Client") != "browser":
        raise HTTPException(403, "Request rejected")

def identity(request):
    token = request.cookies.get(COOKIE, "")
    with lock:
        session = sessions.get(token)
        if session and session[2] > time.monotonic():
            return session[:2]
        sessions.pop(token, None)
    raise HTTPException(401, "Sign in required")

@app.middleware("http")
async def safe_headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response

@app.get("/", response_class=HTMLResponse)
def home():
    return Path(__file__).with_name("static").joinpath("index.html").read_text()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/login")
def login(body: Credentials, request: Request):
    require_client(request)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", body.username):
        raise HTTPException(401, "Invalid username or password")
    role = ehr.login(body.username, body.password)
    if role is None:
        raise HTTPException(401, "Invalid username or password")
    token = secrets.token_urlsafe(32)
    with lock:
        now = time.monotonic()
        for key in list(sessions):
            if sessions[key][2] <= now:
                del sessions[key]
        sessions.pop(request.cookies.get(COOKIE, ""), None)
        if len(sessions) >= 256:
            raise HTTPException(503, "Session capacity reached")
        sessions[token] = (body.username, role, now + TTL)
    response = JSONResponse({"username": body.username, "role": role})
    response.set_cookie(COOKIE, token, max_age=TTL, httponly=True,
                        secure=SECURE, samesite="strict", path="/")
    return response

@app.get("/api/me")
def me(request: Request):
    name, role = identity(request)
    return {"username": name, "role": role}

@app.get("/api/resources/{resource}")
def read_resource(resource: str, request: Request):
    name, role = identity(request)
    try:
        rows = ehr.read(name, role, resource)
    except PermissionError:
        raise HTTPException(403, "Access denied for your assigned role")
    keys = ("id", "name") if resource == "patients" else ("username", "event", "timestamp")
    return {"resource": resource, "rows": [dict(zip(keys, row)) for row in rows]}

@app.post("/api/logout")
def logout(request: Request):
    require_client(request)
    name, _ = identity(request)
    with lock:
        sessions.pop(request.cookies.get(COOKIE, ""), None)
    ehr.log(name, "logout")
    response = JSONResponse({"status": "signed out"})
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=SECURE, samesite="strict")
    return response

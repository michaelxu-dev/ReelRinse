"""Family web app. Run a single ASGI worker. Only bind to loopback or an isolated network."""

import asyncio
import hmac
import json
import math
import os
import secrets
import shutil
import signal
import sqlite3
import sys
import tempfile
import time
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.admin import Admin
from backend.usage import Usage

ROOT = Path(__file__).resolve().parents[1]
STORE = Path(
    os.environ.get("RR_STORAGE", Path(tempfile.gettempdir()) / "reelrinse-jobs")
)
CODE = Path(os.environ["RR_KEY_FILE"]).read_bytes().strip()
if len(CODE) < 16:
    raise RuntimeError("Generate a random family key of at least 16 characters")
CAP = 50_000_000
TTL = 30 * 60
COOKIE = "__Host-reelrinse"
REMEMBER_SECONDS = 90 * 24 * 3600
SESSION_SECONDS = 12 * 3600
AUTH_DIR = Path(os.environ.get("RR_AUTH_DIR", STORE / "access"))
AUTH_DB = AUTH_DIR / "devices.sqlite3"
usage = Usage(AUTH_DIR)
admin = Admin(AUTH_DIR, CODE)
fails = {}
jobs = {}
slot = asyncio.Semaphore(1)


def database():
    return closing(sqlite3.connect(AUTH_DB, isolation_level=None, timeout=2))


def initialize_devices():
    AUTH_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    if AUTH_DIR.is_symlink() or AUTH_DIR.stat().st_uid != os.getuid():
        raise RuntimeError("Unsafe device directory")
    AUTH_DIR.chmod(0o700)
    with database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS devices (
            token BLOB PRIMARY KEY NOT NULL, expires INTEGER NOT NULL, owner TEXT NOT NULL
        )""")
        db.execute("DELETE FROM devices WHERE expires <= ?", (time.time(),))
    AUTH_DB.chmod(0o600)


def fingerprint(sid: str):
    # A code change invalidates prior devices. Never store raw cookie values.
    return hmac.digest(CODE, sid.encode("utf-8"), "sha256")


def remove(j):
    jobs.pop(j["id"], None)
    shutil.rmtree(j["dir"], ignore_errors=True)


def cleanup():
    now = time.time()
    for k, v in list(fails.items()):
        if v[0] < now:
            fails.pop(k, None)
    for j in list(jobs.values()):
        if j.get("expires", now + 1) <= now:
            remove(j)


async def sweep():
    next_expiry = time.monotonic() + 3600
    while True:
        await asyncio.sleep(20)
        cleanup()
        if time.monotonic() >= next_expiry:
            usage.expire()
            next_expiry = time.monotonic() + 3600
        with database() as db:
            db.execute("DELETE FROM devices WHERE expires <= ?", (time.time(),))


@asynccontextmanager
async def lifespan(app):
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    if STORE.is_symlink() or STORE.stat().st_uid != os.getuid():
        raise RuntimeError("Unsafe storage directory")
    STORE.chmod(0o700)
    initialize_devices()
    usage.initialize()
    for folder in STORE.glob("rr-*"):
        if folder.is_dir() and not folder.is_symlink():
            shutil.rmtree(folder)
    task = asyncio.create_task(sweep())
    yield
    task.cancel()
    await asyncio.gather(
        *(stop(j) for j in list(jobs.values())), task, return_exceptions=True
    )


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(req: Request, call_next):
    if not req.url.path.startswith("/api/"):
        return await call_next(req)
    if (
        req.method not in ("GET", "HEAD") or req.url.path.startswith("/api/admin/")
    ) and req.headers.get("x-reelrinse") != "1":
        resp = JSONResponse({"detail": "origin"}, 403)
    else:
        resp = await call_next(req)
    resp.headers["Cache-Control"] = "private, no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def owner(req, required=True):
    sid = req.cookies.get(COOKIE)
    if sid and len(sid) == 43:
        with database() as db:
            row = db.execute(
                "SELECT owner FROM devices WHERE token=? AND expires>?",
                (fingerprint(sid), time.time()),
            ).fetchone()
        if row:
            return row[0]
    if required:
        raise HTTPException(401, "auth")


@app.get("/api/session")
async def session(req: Request):
    return {"authenticated": bool(owner(req, False))}


@app.get("/api/stats")
async def stats():
    try:
        return usage.public()
    except sqlite3.Error:
        raise HTTPException(503, "offline")


@app.post("/api/visits")
async def visit(req: Request):
    # Only the private proxy supplies the visitor metadata. No client payload.
    if (
        req.headers.get("content-length", "0") != "0"
        or "transfer-encoding" in req.headers
    ):
        raise HTTPException(413, "size")
    usage.opened(
        req.headers.get("x-rr-client", ""), req.headers.get("x-rr-country", "XX")
    )
    return Response(status_code=204)


async def chunks(req, limit):
    n = req.headers.get("content-length")
    if n and (not n.isdecimal() or len(n) > 12 or int(n) > limit):
        raise HTTPException(413, "size")
    size = 0
    async for block in req.stream():
        size += len(block)
        if size > limit:
            raise HTTPException(413, "size")
        if block:
            yield block


@app.get("/api/admin/session")
async def admin_session(req: Request):
    return admin.state(req)


@app.post("/api/admin/session")
async def admin_login(req: Request, response: Response):
    try:
        async with asyncio.timeout(10):
            payload = b"".join([block async for block in chunks(req, 1024)])
    except TimeoutError:
        raise HTTPException(408, "offline")
    return await admin.login(req, response, payload)


@app.delete("/api/admin/session")
async def admin_logout(req: Request, response: Response):
    return admin.logout(req, response)


@app.get("/api/admin/report")
async def admin_report(req: Request, days: int = 1, view: str = "ips", page: int = 1):
    admin.require(req)
    if (
        days not in (1, 7, 30)
        or view not in ("ips", "events")
        or not 1 <= page <= 1_000_000
    ):
        raise HTTPException(400, "invalid")
    try:
        return await asyncio.to_thread(usage.dashboard, days, view, page)
    except sqlite3.Error:
        raise HTTPException(503, "offline")


@app.post("/api/session")
async def login(req: Request, response: Response, remember: bool = True):
    cleanup()
    ip = req.headers.get("x-rr-client", "local")
    try:
        async with asyncio.timeout(15):
            code = b"".join([b async for b in chunks(req, 128)]).strip()
    except TimeoutError:
        raise HTTPException(408, "offline")
    expiry, n = fails.get(ip, (time.time() + 300, 0))
    if n >= 10 or len(fails) > 2000:
        raise HTTPException(429, "slow")
    if not secrets.compare_digest(CODE, code):
        fails[ip] = (expiry, n + 1)
        raise HTTPException(401, "code")
    fails.pop(ip, None)
    sid = secrets.token_urlsafe(32)
    duration = REMEMBER_SECONDS if remember else SESSION_SECONDS
    with database() as db:
        db.execute(
            "INSERT INTO devices(token, expires, owner) VALUES(?,?,?)",
            (fingerprint(sid), int(time.time()) + duration, secrets.token_hex(16)),
        )
    response.set_cookie(
        COOKIE,
        sid,
        max_age=duration if remember else None,
        secure=True,
        httponly=True,
        samesite="strict",
        path="/",
    )
    return {"authenticated": True}


@app.delete("/api/session")
async def logout(req: Request, response: Response):
    uid = owner(req, False)
    if uid:
        with database() as db:
            db.execute(
                "DELETE FROM devices WHERE token=?", (fingerprint(req.cookies[COOKIE]),)
            )
    response.delete_cookie(
        COOKIE, path="/", secure=True, httponly=True, samesite="strict"
    )
    await asyncio.gather(*(stop(j) for j in list(jobs.values()) if j["owner"] == uid))
    return {"authenticated": False}


def options(mode, box, trim):
    if mode == "auto":
        return {"mode": mode, "trim": trim}
    try:
        x, y, w, h = map(float, box.split(","))
        if (
            mode != "box"
            or not all(math.isfinite(a) and 0 <= a <= 1 for a in (x, y, w, h))
            or x + w > 1.000001
            or y + h > 1.000001
            or not 0 < w * h <= 0.2
        ):
            raise ValueError
    except (ValueError, TypeError):
        raise HTTPException(400, "box")
    return {"mode": mode, "box": [x, y, w, h], "trim": trim}


async def process(j, opts):
    proc = None
    try:
        async with slot, asyncio.timeout(480):
            j["stage"] = "checking"
            env = {
                "PATH": os.environ["PATH"],
                "PYTHONPATH": str(ROOT),
                "HOME": str(j["dir"]),
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "backend.video",
                json.dumps(opts),
                cwd=j["dir"],
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                start_new_session=True,
            )
            async for line in proc.stdout:
                j.update(json.loads(line))
            if await proc.wait() or j["stage"] != "verified":
                j.update(stage="failed", error=j.get("error", "process"))
            else:
                j.update(stage="done", progress=100)
                usage.completed()
    except asyncio.CancelledError:
        j.update(stage="failed", error="cancel")
        raise
    except (OSError, ValueError, TimeoutError, RuntimeError):
        j.update(stage="failed", error="process")
    finally:
        if proc and proc.returncode is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await proc.wait()
        for path in j["dir"].glob("*"):
            if path.is_file() and (path.name != "result.mp4" or j["stage"] != "done"):
                path.unlink(missing_ok=True)
        j["expires"] = int(time.time()) + TTL


async def stop(j):
    task = j.get("task")
    if task and not task.done():
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    remove(j)


def public(j):
    return {k: v for k, v in j.items() if k not in ("owner", "dir", "task")}


def mine(req, jid):
    uid = owner(req)
    cleanup()
    j = jobs.get(jid)
    if not j or j["owner"] != uid:
        raise HTTPException(404, "expired")
    return j


@app.post("/api/jobs", status_code=202)
async def create(req: Request, mode: str = "auto", box: str = "", trim: bool = False):
    uid = owner(req)
    opts = options(mode, box, trim)
    cleanup()
    if len(jobs) >= 8 or any(j["owner"] == uid for j in jobs.values()):
        raise HTTPException(409, "busy")
    if shutil.disk_usage(STORE).free < 800_000_000:
        raise HTTPException(409, "busy")
    jid = secrets.token_hex(16)
    j = jobs[jid] = {
        "id": jid,
        "owner": uid,
        "upload": req.headers.get("x-rr-upload", "")[:40],
        "dir": Path(tempfile.mkdtemp(prefix="rr-", dir=STORE)),
        "stage": "uploading",
        "progress": 0,
    }
    try:
        path = j["dir"] / "input.mov"
        async with asyncio.timeout(240):
            with path.open("xb") as out:
                async for block in chunks(req, CAP):
                    if jid not in jobs:
                        raise HTTPException(409, "cancel")
                    out.write(block)
        with path.open("rb") as src:
            if src.read(12)[4:8] not in (b"ftyp", b"wide", b"mdat", b"moov", b"free"):
                raise HTTPException(400, "format")
        if jid not in jobs:
            raise HTTPException(409, "cancel")
        j["stage"] = "queued"
        j["task"] = asyncio.create_task(process(j, opts))
        return public(j)
    except TimeoutError:
        remove(j)
        raise HTTPException(408, "offline")
    except BaseException:
        remove(j)
        raise


@app.get("/api/jobs")
async def current(req: Request):
    uid = owner(req)
    cleanup()
    return [public(j) for j in reversed(list(jobs.values())) if j["owner"] == uid]


@app.get("/api/jobs/{jid}")
async def status(req: Request, jid: str):
    return public(mine(req, jid))


@app.delete("/api/jobs/{jid}")
async def discard(req: Request, jid: str):
    await stop(mine(req, jid))
    return {"deleted": True}


@app.api_route("/api/jobs/{jid}/file", methods=["GET", "HEAD"])
async def media(req: Request, jid: str, preview: bool = False):
    j = mine(req, jid)
    if "," in req.headers.get("range", ""):
        raise HTTPException(416, "range")
    if j["stage"] != "done":
        raise HTTPException(409, "busy")
    return FileResponse(
        j["dir"] / "result.mp4",
        media_type="video/mp4",
        filename="ReelRinse-" + jid[:6] + ".mp4",
        content_disposition_type="inline" if preview else "attachment",
    )


if (ROOT / "studio/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "studio/dist", html=True))

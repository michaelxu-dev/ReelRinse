"""Single-owner admin access. Enrollment can only be started on the processor."""

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import tempfile
import time
from pathlib import Path

from fastapi import HTTPException, Request, Response

COOKIE = "__Host-rr-admin"
SESSION_SECONDS = 1800
SETUP_SECONDS = 86400
WINDOW = 600
FILE = "admin.secret"


def verifier(password, salt):
    return hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=2**17,
        r=8,
        p=1,
        dklen=32,
        maxmem=192 * 1024**2,
    ).hex()


def save(path, password, until=0):
    salt = secrets.token_hex(16)
    data = {"salt": salt, "verifier": verifier(password, salt), "setup_until": until}
    # The verifier is never served. Replace it atomically, including on rotation.
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        json.dump(data, f)
    os.replace(f.name, path)


def enroll(directory, reset=False):
    if (
        not directory.is_dir()
        or directory.is_symlink()
        or directory.stat().st_uid != os.getuid()
    ):
        raise ValueError("Start the API first and check the private directory.")
    path = directory / FILE
    if path.exists() and not reset:
        raise ValueError(
            "Admin already configured. Use --reset only to revoke the existing password."
        )
    code = secrets.token_urlsafe(18)
    save(path, code, int(time.time()) + SETUP_SECONDS)
    return code


def read(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        raise HTTPException(503, "disabled")


class Admin:
    def __init__(self, directory, family):
        self.path = directory / FILE
        self.family = family
        self.sessions = {}
        self.failures = {}
        self.lock = asyncio.Lock()

    def state(self, req: Request):
        cfg = read(self.path)
        pending = cfg["setup_until"]
        if pending and time.time() >= pending:
            raise HTTPException(503, "expired_setup")
        sid = req.cookies.get(COOKIE)
        expiry, salt = self.sessions.get(sid, (0, None))
        valid = bool(not pending and expiry > time.time() and salt == cfg["salt"])
        return {
            "setup": bool(pending),
            "authenticated": valid,
            "expires": expiry if valid else 0,
        }

    def require(self, req):
        if not self.state(req)["authenticated"]:
            raise HTTPException(401, "auth")

    def logout(self, req, response: Response):
        self.sessions.pop(req.cookies.get(COOKIE), None)
        response.delete_cookie(
            COOKIE, path="/", secure=True, httponly=True, samesite="strict"
        )
        return {"authenticated": False}

    async def login(self, req, response: Response, payload):
        try:
            data = json.loads(payload)
            password = data["password"]
            new = data.get("newPassword", "")
            if not all(
                isinstance(v, str) and len(v.encode()) <= 256 for v in (password, new)
            ):
                raise ValueError
        except (ValueError, KeyError, TypeError, RecursionError):
            raise HTTPException(400, "invalid")
        if self.lock.locked():
            raise HTTPException(429, "busy")
        async with self.lock:
            cfg = read(self.path)
            now = int(time.time())
            setup = cfg["setup_until"]
            if setup and now >= setup:
                raise HTTPException(503, "expired_setup")
            ip = req.headers.get("x-rr-client", "local")
            self.failures = {k: v for k, v in self.failures.items() if v[0] > now}
            until, attempts = self.failures.get(ip, (now + WINDOW, 0))
            if attempts >= 5 or len(self.failures) >= 2048:
                raise HTTPException(
                    429, "slow", headers={"Retry-After": str(until - now)}
                )
            if setup and (
                len(new.strip()) < 12 or new != new.strip() or new == password
            ):
                raise HTTPException(400, "weak")
            if not setup and new:
                raise HTTPException(401, "auth")
            check = await asyncio.to_thread(verifier, password, cfg["salt"])
            if not secrets.compare_digest(check, cfg["verifier"]):
                self.failures[ip] = (until, attempts + 1)
                raise HTTPException(401, "auth")
            if read(self.path)["salt"] != cfg["salt"]:
                raise HTTPException(401, "auth")
            if setup:
                if secrets.compare_digest(new.lower().encode(), self.family.lower()):
                    raise HTTPException(400, "weak")
                await asyncio.to_thread(save, self.path, new)
                cfg = read(self.path)
                self.sessions.clear()
            self.failures.pop(ip, None)
            self.sessions = {k: v for k, v in self.sessions.items() if v[0] > now}
            self.sessions.pop(req.cookies.get(COOKIE), None)
            sid = secrets.token_urlsafe(32)
            expiry = now + SESSION_SECONDS
            self.sessions[sid] = (expiry, cfg["salt"])
            response.set_cookie(
                COOKIE,
                sid,
                max_age=SESSION_SECONDS,
                path="/",
                httponly=True,
                secure=True,
                samesite="strict",
            )
            return {"authenticated": True, "setup": False, "expires": expiry}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Create a one-time setup code valid for 24 hours."
    )
    default = Path.home() / "Library/Application Support/ReelRinse/jobs"
    directory = Path(os.environ.get("RR_STORAGE", default)) / "access"
    parser.add_argument(
        "--directory", type=Path, default=os.environ.get("RR_AUTH_DIR", directory)
    )
    parser.add_argument(
        "--reset", action="store_true", help="Revoke the password and all sessions"
    )
    args = parser.parse_args()
    try:
        print(enroll(args.directory, args.reset))
    except ValueError as err:
        parser.exit(1, str(err) + "\n")

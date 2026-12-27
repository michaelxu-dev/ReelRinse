"""Exercise the real API and FFmpeg pipeline in an isolated temporary directory."""

import os
import secrets
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.admin import COOKIE as ADMIN_COOKIE
from backend.admin import Admin, enroll
from backend.usage import Usage


class Family(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        cls.secret = secrets.token_hex(16)
        key = folder / "access"
        key.write_text(cls.secret)
        with patch.dict(
            os.environ,
            RR_KEY_FILE=str(key),
            RR_STORAGE=str(folder / "jobs"),
            RR_AUTH_DIR=str(folder / "device-data"),
        ):
            from backend import app
        if app.STORE != folder / "jobs":
            raise RuntimeError("Run these tests in a separate Python process")
        cls.api = app
        cls.data = (app.ROOT / "docs/assets/lighthouse.mp4").read_bytes()
        cls.path = "/api/jobs?mode=box&box=0.2361,0.1611,0.1858,0.0611"

    def client(self):
        return TestClient(
            self.api.app, base_url="https://testserver", headers={"X-ReelRinse": "1"}
        )

    def setUp(self):
        self.api.fails.clear()
        self.api.jobs.clear()
        self.client1 = self.enterContext(self.client())
        self.signin(self.client1)

    def signin(self, c):
        login = c.post("/api/session", content=self.secret)
        self.assertEqual(login.status_code, 200)
        cookie = login.headers["set-cookie"].lower()
        for attr in ("secure", "httponly", "samesite=strict", "max-age=7776000"):
            self.assertIn(attr, cookie)

    def test_authorization(self):
        with TestClient(self.api.app, base_url="https://testserver") as client:
            self.assertEqual(client.get("/api/jobs").status_code, 401)
            self.assertEqual(
                client.post("/api/session", content=self.secret).status_code, 403
            )
        self.assertEqual(self.client1.delete("/api/session").status_code, 200)
        self.assertEqual(self.client1.get("/api/jobs").status_code, 401)
        for _ in range(10):
            self.assertEqual(
                self.client1.post("/api/session", content="wrong").status_code, 401
            )
        self.assertEqual(
            self.client1.post("/api/session", content="wrong").status_code, 429
        )

    def test_admin_separate_credentials_and_revocation(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        gate = Admin(root, self.api.CODE)
        self.enterContext(patch.object(self.api, "admin", gate))
        c = self.client1
        session = "/api/admin/session"
        report = "/api/admin/report"
        self.assertEqual(c.get(report).status_code, 503)
        code = enroll(root)
        new = secrets.token_urlsafe(20)
        self.assertTrue(c.get(session).json()["setup"])
        self.assertEqual(c.get(report).status_code, 401)
        self.assertEqual(
            c.post(
                session, json={"password": self.secret, "newPassword": new}
            ).status_code,
            401,
        )
        self.assertEqual(
            c.post(
                session, json={"password": code, "newPassword": self.secret}
            ).status_code,
            400,
        )
        self.assertEqual(c.post(session, content=b"x" * 1025).status_code, 413)
        res = c.post(session, json={"password": code, "newPassword": new})
        self.assertEqual(res.status_code, 200)
        for flag in ("secure", "httponly", "samesite=strict", "max-age=1800"):
            self.assertIn(flag, res.headers["set-cookie"].lower())
        self.assertEqual(gate.path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(new, gate.path.read_text())
        self.assertNotIn(code, gate.path.read_text())
        saved = c.cookies.get(ADMIN_COOKIE)
        self.assertFalse(c.get(session).json()["setup"])
        self.assertEqual(c.get(report).status_code, 200)
        self.assertIn("no-store", c.get(report).headers["cache-control"])
        for query in ("?days=0", "?page=-1", "?view=all"):
            self.assertEqual(c.get(report + query).status_code, 400)
        self.assertEqual(c.delete(session).status_code, 200)
        self.assertTrue(c.get("/api/session").json()["authenticated"])
        c.cookies.clear()
        c.cookies.set(ADMIN_COOKIE, saved)
        self.assertEqual(c.get(report).status_code, 401)
        c.cookies.clear()
        for invalid in (code, self.secret):
            self.assertEqual(
                c.post(session, json={"password": invalid}).status_code, 401
            )
        self.assertEqual(c.post(session, json={"password": new}).status_code, 200)
        self.assertEqual(c.get("/api/jobs").status_code, 401)
        with patch("backend.admin.time.time", return_value=time.time() + 1801):
            self.assertEqual(c.get(report).status_code, 401)
        enroll(root, reset=True)
        self.assertEqual(c.get(report).status_code, 401)
        with patch("backend.admin.time.time", return_value=time.time() + 86401):
            self.assertEqual(c.get(session).status_code, 503)

    def test_admin_rate_limit(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        gate = Admin(root, self.api.CODE)
        self.enterContext(patch.object(self.api, "admin", gate))
        enroll(root)
        for expected in (401, 401, 401, 401, 401, 429):
            r = self.client1.post(
                "/api/admin/session",
                json={"password": "wrong", "newPassword": "invalid-attempt"},
            )
            self.assertEqual(r.status_code, expected)
        self.assertIn("retry-after", r.headers)
        self.assertTrue(self.client1.get("/api/session").json()["authenticated"])

    def test_admin_rolling_ranges_pagination_and_privacy(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        usage = Usage(root)
        usage.initialize()
        self.assertEqual(usage.dashboard(1, "events", 1)["records"], [])
        now = 2_000_000_000
        rows = [(now - i, "192.0.2.1", "CA") for i in range(21)] + [
            (now - 86400 + 1, None, "XX"),
            (now - 86400, "192.0.2.2", "US"),
            (now - 7 * 86400, "192.0.2.3", "US"),
            (now - 30 * 86400, "192.0.2.4", "CA"),
        ]
        with usage.connect() as db, db:
            db.executemany("INSERT INTO visits VALUES(?,?,?)", rows)
        with patch("backend.usage.time.time", return_value=now):
            daily = usage.dashboard(1, "ips", 1)
            self.assertEqual(
                (daily["views"], daily["unique"], daily["rows"]), (22, 1, 2)
            )
            self.assertEqual(daily["records"][0]["hits"], 21)
            self.assertEqual(daily["trend"][0], 1)
            self.assertEqual(daily["trend"][-1], 21)
            for days, size in [(1, 22), (7, 23), (30, 24)]:
                r = usage.dashboard(days, "events", 2)
                self.assertEqual(
                    (r["views"], r["pages"], len(r["records"])), (size, 2, size - 20)
                )
                self.assertEqual(sum(r["trend"]), size)
                self.assertEqual(sum(region["views"] for region in r["regions"]), size)
        self.assertEqual(set(usage.public()), {"since", "processed"})

    def test_remembered_device_survives_restart(self):
        api = self.api
        token = self.client1.cookies.get(api.COOKIE)
        self.assertNotIn(token.encode(), api.AUTH_DB.read_bytes())
        self.assertNotIn(self.secret.encode(), api.AUTH_DB.read_bytes())
        with self.client() as other:
            other.cookies.set(api.COOKIE, token)
            self.assertTrue(other.get("/api/session").json()["authenticated"])
            with patch.object(api, "CODE", secrets.token_bytes(32)):
                self.assertFalse(other.get("/api/session").json()["authenticated"])
        self.assertEqual(self.client1.delete("/api/session").status_code, 200)
        self.client1.cookies.set(api.COOKIE, token)
        self.assertEqual(self.client1.get("/api/jobs").status_code, 401)

    def test_remember_expires_and_session_only(self):
        api = self.api
        c = self.client1
        old = c.cookies.get(api.COOKIE)
        with api.database() as db:
            expiry = db.execute(
                "SELECT expires FROM devices WHERE token=?", (api.fingerprint(old),)
            ).fetchone()[0]
            self.assertAlmostEqual(expiry - time.time(), 90 * 86400, delta=3)
            db.execute(
                "UPDATE devices SET expires=? WHERE token=?",
                (int(time.time()) - 1, api.fingerprint(old)),
            )
        self.assertFalse(c.get("/api/session").json()["authenticated"])
        self.assertEqual(c.post(self.path, content=self.data).status_code, 401)
        attempt = c.post("/api/session?remember=false", content=self.secret)
        self.assertEqual(attempt.status_code, 200)
        self.assertNotIn("max-age", attempt.headers["set-cookie"].lower())
        self.assertNotIn("expires", attempt.headers["set-cookie"].lower())
        self.assertTrue(c.get("/api/session").json()["authenticated"])
        short = c.cookies.get(api.COOKIE)
        with api.database() as db:
            expiry = db.execute(
                "SELECT expires FROM devices WHERE token=?", (api.fingerprint(short),)
            ).fetchone()[0]
            self.assertAlmostEqual(expiry - time.time(), 12 * 3600, delta=3)

    def test_upload_limits(self):
        c = self.client1
        for box in ["0,0,1,1", "0,0,0.5", "0,nan,.1,.3", "0.9,0,.2,.1", "-.1,.1,.2,.1"]:
            self.assertEqual(
                c.post(
                    "/api/jobs?mode=box&box=" + box, content=self.data[:100]
                ).status_code,
                400,
            )
        with patch.object(self.api, "CAP", 5000):
            self.assertEqual(c.post(self.path, content=self.data).status_code, 413)
            self.assertEqual(
                c.post(
                    self.path, content=iter([self.data[:3000], self.data[:3000]])
                ).status_code,
                413,
            )
        self.assertEqual(c.post(self.path, content=b"not a movie").status_code, 400)
        self.assertEqual(list(self.api.STORE.iterdir()), [])

    def test_cancel(self):
        c = self.client1
        before = c.get("/api/stats").json()
        job = c.post(self.path, content=self.data).json()
        self.assertEqual(c.post(self.path, content=self.data).status_code, 409)
        url = "/api/jobs/" + job["id"]
        self.assertEqual(c.delete(url).status_code, 200)
        self.assertEqual(c.get(url).status_code, 404)
        self.assertEqual(c.get("/api/stats").json(), before)
        self.assertEqual(list(self.api.STORE.iterdir()), [])

    def test_failed_job_not_counted(self):
        c = self.client1
        before = c.get("/api/stats").json()
        job = c.post(self.path, content=self.data[:20]).json()
        url = "/api/jobs/" + job["id"]
        for _ in range(100):
            if c.get(url).json()["stage"] == "failed":
                break
            time.sleep(0.05)
        self.assertEqual(c.get(url).json()["stage"], "failed")
        self.assertEqual(c.get("/api/stats").json(), before)

    def test_private_visits_and_expiry(self):
        c = self.client1
        c.cookies.clear()
        stats = c.get("/api/stats").json()
        self.assertEqual(set(stats), {"since", "processed"})
        self.assertGreater(stats["since"], 0)
        self.assertIn(c.get("/api/visits").status_code, (404, 405))
        self.assertEqual(c.get("/usage.sqlite3").status_code, 404)
        self.assertEqual(c.post("/api/visits", content="unexpected").status_code, 413)
        for ip, country in [
            ("192.0.2.1", "CA"),
            ("192.0.2.1", "CA"),
            ("2001:db8::01", "US"),
            ("invalid", "invalid"),
        ]:
            response = c.post(
                "/api/visits", headers={"x-rr-client": ip, "x-rr-country": country}
            )
            self.assertEqual(response.status_code, 204)
            self.assertEqual(response.content, b"")
            c.get("/api/session")
            self.assertEqual(c.get("/api/stats").json(), stats)
        usage = self.api.usage
        self.assertEqual(usage.path.stat().st_mode & 0o777, 0o600)
        with usage.connect() as db, db:
            self.assertEqual(
                db.execute("SELECT count(*),count(DISTINCT ip) FROM visits").fetchone(),
                (4, 2),
            )
            self.assertEqual(
                db.execute("SELECT country FROM visits WHERE ip IS NULL").fetchone(),
                ("XX",),
            )
            db.execute("UPDATE visits SET opened=1 WHERE country='CA'")
        usage.initialize()
        self.assertEqual(usage.public(), stats)
        with usage.connect(readonly=True) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM visits").fetchone(), (2,))
            self.assertEqual(db.execute("SELECT opens FROM totals").fetchone(), (4,))

    def test_range_ownership_and_expiry(self):
        c = self.client1
        before = c.get("/api/stats").json()
        job = c.post(self.path, content=self.data).json()
        url = "/api/jobs/" + job["id"]
        self.assertEqual(c.get("/api/jobs").json()[0]["id"], job["id"])
        for _ in range(200):
            state = c.get(url).json()
            if state["stage"] in ("done", "failed"):
                break
            time.sleep(0.1)
        self.assertEqual(state["stage"], "done")
        after = c.get("/api/stats").json()
        self.assertEqual(after, {**before, "processed": before["processed"] + 1})
        self.assertEqual(state["trimmed"], 0)
        self.assertEqual(state["frames"], 192)
        res = c.get(url + "/file")
        self.assertIn("attachment", res.headers["content-disposition"])
        self.assertIn("no-store", res.headers["cache-control"])
        self.assertEqual(len(res.content), state["size"])
        seg = c.get(url + "/file?preview=1", headers={"range": "bytes=0-1023"})
        self.assertEqual(seg.status_code, 206)
        self.assertEqual(seg.content, res.content[:1024])
        self.assertEqual(c.get("/api/stats").json(), after)
        self.assertIn("inline", seg.headers["content-disposition"])
        c.cookies.clear()
        self.signin(c)
        self.assertEqual(c.get(url + "/file").status_code, 404)
        self.assertEqual(c.delete(url).status_code, 404)
        self.assertEqual(c.get("/api/jobs").json(), [])
        self.api.jobs[job["id"]]["expires"] = time.time() - 1
        self.api.cleanup()
        self.api.usage.initialize()
        self.assertEqual(c.get("/api/stats").json(), after)
        self.assertEqual(list(self.api.STORE.iterdir()), [])


if __name__ == "__main__":
    unittest.main()

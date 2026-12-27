"""Persistent processing totals and a private, expiring page access log."""

import argparse
import ipaddress
import logging
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

DAY = 86400
RETENTION = 30 * DAY
LOG = logging.getLogger("uvicorn.error")


class Usage:
    def __init__(self, directory):
        self.path = Path(directory) / "usage.sqlite3"

    def connect(self, readonly=False):
        mode = "ro" if readonly else "rw"
        return closing(
            sqlite3.connect(
                f"{self.path.resolve().as_uri()}?mode={mode}", uri=True, timeout=0.2
            )
        )

    def initialize(self):
        # The parent is the same private, persistent directory used for devices.
        self.path.touch(mode=0o600, exist_ok=True)
        self.path.chmod(0o600)
        with self.connect() as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS totals (
                id INTEGER PRIMARY KEY CHECK (id=1), since INTEGER NOT NULL,
                processed INTEGER NOT NULL DEFAULT 0, opens INTEGER NOT NULL DEFAULT 0
            )""")
            db.execute(
                "INSERT OR IGNORE INTO totals(id,since) VALUES(1,?)",
                (int(time.time()),),
            )
            db.execute("""CREATE TABLE IF NOT EXISTS visits (
                opened INTEGER NOT NULL, ip TEXT, country TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS opened_at ON visits(opened)")
        self.expire()

    def expire(self):
        try:
            with self.connect() as db, db:
                db.execute("PRAGMA secure_delete=ON")
                db.execute(
                    "DELETE FROM visits WHERE opened <= ?", (time.time() - RETENTION,)
                )
        except sqlite3.Error:
            LOG.warning("Could not expire access records")

    def opened(self, address, country):
        try:
            ip = str(ipaddress.ip_address(address)) if "%" not in address else None
        except ValueError:
            ip = None
        if not re.fullmatch(r"[A-Z]{2}|T1", country):
            country = "XX"
        try:
            with self.connect() as db, db:
                db.execute(
                    "INSERT INTO visits VALUES(?,?,?)", (int(time.time()), ip, country)
                )
                db.execute("UPDATE totals SET opens=opens+1 WHERE id=1")
        except sqlite3.Error:
            LOG.warning("Could not record page view")

    def completed(self):
        # Called once on the verified -> done transition, never on a file read.
        try:
            with self.connect() as db, db:
                db.execute("UPDATE totals SET processed=processed+1 WHERE id=1")
        except sqlite3.Error:
            LOG.warning("Could not record completed video")

    def public(self):
        with self.connect(readonly=True) as db:
            since, processed = db.execute(
                "SELECT since,processed FROM totals"
            ).fetchone()
        return {"since": since, "processed": processed}

    def dashboard(self, days, view, page):
        """One read snapshot, using the same rolling windows as the CLI."""
        now = int(time.time())
        start = now - days * DAY
        step = 3600 if days == 1 else DAY
        trend = [0] * (24 if days == 1 else days)
        limit = 20
        with self.connect(readonly=True) as db:
            db.execute("BEGIN")
            since, processed, total = db.execute(
                "SELECT since,processed,opens FROM totals"
            ).fetchone()
            views, unique, unknown = db.execute(
                """SELECT count(*),count(DISTINCT ip),count(*)-count(ip)
                   FROM visits WHERE opened>? AND opened<=?""",
                (start, now),
            ).fetchone()
            for index, count in db.execute(
                """SELECT (opened-?-1)/?, count(*) FROM visits
                   WHERE opened>? AND opened<=? GROUP BY 1""",
                (start, step, start, now),
            ):
                trend[index] = count
            regions = [
                {"country": country, "views": count, "unique": ips}
                for country, count, ips in db.execute(
                    """SELECT country,count(*),count(DISTINCT ip) FROM visits
                       WHERE opened>? AND opened<=? GROUP BY country
                       ORDER BY count(*) DESC,country""",
                    (start, now),
                )
            ]
            grouped = view == "ips"
            rows = unique + int(unknown > 0) if grouped else views
            pages = max(1, (rows + limit - 1) // limit)
            page = min(page, pages)
            # The latest record supplies the region for an IP seen in several regions.
            query = (
                """
                WITH ranked AS (
                  SELECT opened,country,ip,count(*) OVER (PARTITION BY ip) AS hits,
                         row_number() OVER (PARTITION BY ip ORDER BY opened DESC,rowid DESC) AS seq
                  FROM visits WHERE opened>? AND opened<=?
                )
                SELECT opened,country,ip,hits FROM ranked WHERE seq=1
                ORDER BY opened DESC,ip LIMIT ? OFFSET ?
            """
                if grouped
                else """
                SELECT opened,country,ip,1 FROM visits WHERE opened>? AND opened<=?
                ORDER BY opened DESC,rowid DESC LIMIT ? OFFSET ?
            """
            )
            records = [
                {"opened": opened, "country": country, "ip": ip, "hits": hits}
                for opened, country, ip, hits in db.execute(
                    query, (start, now, limit, (page - 1) * limit)
                )
            ]
        return {
            "now": now,
            "since": since,
            "start": start,
            "step": step,
            "days": days,
            "view": view,
            "views": views,
            "unique": unique,
            "total": total,
            "processed": processed,
            "trend": trend,
            "regions": regions,
            "records": records,
            "page": page,
            "pages": pages,
            "rows": rows,
        }


def report(usage, days, limit, detail=False):
    now = int(time.time())
    start = now - days * DAY
    with usage.connect(readonly=True) as db:
        db.execute("BEGIN")
        since, processed, opens = db.execute(
            "SELECT since,processed,opens FROM totals"
        ).fetchone()
        print(
            "ReelRinse  ·  访问统计    ",
            datetime.fromtimestamp(now).astimezone().strftime("%Y-%m-%d %H:%M %Z"),
        )
        print(
            f"自 {datetime.fromtimestamp(since):%Y-%m-%d} 起    累计打开 {opens} 次    成功处理 {processed} 个视频"
        )
        for window in sorted({1, 7, days}):
            count, unique = db.execute(
                "SELECT count(*),count(DISTINCT ip) FROM visits WHERE opened>?",
                (now - window * DAY,),
            ).fetchone()
            label = "24 小时" if window == 1 else f"{window} 天"
            print(f"近 {label}    打开 {count} 次    独立 IP {unique} 个")
        print(f"\n近 {days} 天按国家或地区汇总    打开次数    独立 IP")
        for country, total, unique in db.execute(
            """SELECT country,count(*),count(DISTINCT ip) FROM visits
               WHERE opened>? GROUP BY country ORDER BY count(*) DESC,country""",
            (start,),
        ):
            print(f"  {country:>2}                  {total:>10}    {unique:>7}")
        if detail:
            print(f"\n近 {days} 天访问明细（最多 {limit} 条，时间按本机显示）")
            print("打开时间               地区    IP")
            for stamp, country, ip in db.execute(
                """SELECT opened,country,ip FROM visits WHERE opened>?
                   ORDER BY opened DESC, rowid DESC LIMIT ?""",
                (start, limit),
            ):
                print(
                    f"{datetime.fromtimestamp(stamp):%Y-%m-%d %H:%M:%S}    {country}      {ip or '未知'}"
                )
        else:
            print(f"\n近 {days} 天最近访问的 IP（最多 {limit} 条，时间按本机显示）")
            print("最后访问时间           地区    次数    IP")
            for stamp, country, count, ip in db.execute(
                """SELECT max(opened),country,count(*),ip FROM visits WHERE opened>?
                   GROUP BY ip,country ORDER BY max(opened) DESC LIMIT ?""",
                (start, limit),
            ):
                print(
                    f"{datetime.fromtimestamp(stamp):%Y-%m-%d %H:%M:%S}    {country}  {count:>6}    {ip or '未知'}"
                )
        print("\n刷新页面会再记一次。独立 IP 只能估计访客数。XX 表示地区未知。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="只读查看 ReelRinse 本机访问统计")
    default = Path.home() / "Library/Application Support/ReelRinse/jobs"
    directory = Path(os.environ.get("RR_STORAGE", default)) / "access"
    parser.add_argument("--directory", default=os.environ.get("RR_AUTH_DIR", directory))
    parser.add_argument(
        "--days", type=int, default=30, choices=range(1, 31), metavar="1-30"
    )
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--detail", action="store_true", help="逐条列出访问时间和 IP")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit 必须是正整数")
    try:
        report(Usage(args.directory), args.days, args.limit, args.detail)
    except sqlite3.Error:
        parser.exit(
            1, "暂时无法读取本地统计文件，请确认处理服务已启动并检查 --directory。\n"
        )

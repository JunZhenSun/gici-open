#!/usr/bin/env python3
import json
import sqlite3
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "control.db"
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS flight_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            drone_id TEXT NOT NULL,
            operator TEXT NOT NULL,
            altitude_limit INTEGER NOT NULL,
            area_name TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS geo_fences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            max_altitude INTEGER NOT NULL,
            center_lat REAL NOT NULL,
            center_lng REAL NOT NULL,
            radius_m INTEGER NOT NULL
        )
        """
    )

    cur.execute("SELECT COUNT(*) AS count FROM geo_fences")
    if cur.fetchone()["count"] == 0:
        fences = [
            ("机场禁飞圈", 0, 39.9042, 116.4074, 2000),
            ("城市通航试验区", 120, 39.9142, 116.4174, 1200),
            ("应急救援走廊", 150, 39.8942, 116.3974, 800),
        ]
        cur.executemany(
            "INSERT INTO geo_fences(name, max_altitude, center_lat, center_lng, radius_m) VALUES(?,?,?,?,?)",
            fences,
        )

    cur.execute("SELECT COUNT(*) AS count FROM flight_plans")
    if cur.fetchone()["count"] == 0:
        plans = [
            ("UAV-1001", "华北巡检队", 110, "城市通航试验区", "approved", datetime.utcnow().isoformat()),
            ("UAV-1002", "东城应急中心", 140, "应急救援走廊", "pending", datetime.utcnow().isoformat()),
        ]
        cur.executemany(
            """
            INSERT INTO flight_plans(drone_id, operator, altitude_limit, area_name, status, created_at)
            VALUES(?,?,?,?,?,?)
            """,
            plans,
        )

    conn.commit()
    conn.close()


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _text(self, code, text, content_type="text/html; charset=utf-8"):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def _serve_static(self, relpath: str):
        target = (STATIC_DIR / relpath).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.exists():
            self._text(404, "not found", "text/plain; charset=utf-8")
            return

        ctype = "text/plain; charset=utf-8"
        if target.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"

        self._text(200, target.read_text(encoding="utf-8"), ctype)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            html = (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")
            self._text(200, html)
            return

        if parsed.path.startswith("/static/"):
            self._serve_static(parsed.path.replace("/static/", "", 1))
            return

        if parsed.path == "/api/health":
            self._json(200, {"status": "ok", "service": "low-altitude-control"})
            return

        if parsed.path == "/api/flight-plans":
            conn = get_conn()
            rows = conn.execute(
                "SELECT id, drone_id, operator, altitude_limit, area_name, status, created_at FROM flight_plans ORDER BY id DESC"
            ).fetchall()
            conn.close()
            self._json(200, [dict(r) for r in rows])
            return

        if parsed.path == "/api/geo-fences":
            conn = get_conn()
            rows = conn.execute(
                "SELECT id, name, max_altitude, center_lat, center_lng, radius_m FROM geo_fences ORDER BY id"
            ).fetchall()
            conn.close()
            self._json(200, [dict(r) for r in rows])
            return

        self._json(404, {"error": "Not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/flight-plans":
            data = self._read_json()
            required = ["drone_id", "operator", "altitude_limit", "area_name"]
            missing = [k for k in required if not data.get(k)]
            if missing:
                self._json(400, {"error": f"missing fields: {', '.join(missing)}"})
                return

            conn = get_conn()
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO flight_plans(drone_id, operator, altitude_limit, area_name, status, created_at)
                VALUES(?,?,?,?,?,?)
                """,
                (
                    data["drone_id"],
                    data["operator"],
                    int(data["altitude_limit"]),
                    data["area_name"],
                    "pending",
                    datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()
            plan_id = cur.lastrowid
            conn.close()
            self._json(201, {"id": plan_id, "message": "flight plan created"})
            return

        self._json(404, {"error": "Not found"})

    def do_PATCH(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/flight-plans/") and parsed.path.endswith("/status"):
            parts = parsed.path.strip("/").split("/")
            if len(parts) != 4:
                self._json(404, {"error": "Not found"})
                return

            plan_id = int(parts[2])
            data = self._read_json()
            new_status = data.get("status")
            if new_status not in {"pending", "approved", "rejected"}:
                self._json(400, {"error": "status must be pending/approved/rejected"})
                return

            conn = get_conn()
            cur = conn.cursor()
            cur.execute("UPDATE flight_plans SET status = ? WHERE id = ?", (new_status, plan_id))
            conn.commit()
            affected = cur.rowcount
            conn.close()
            if affected == 0:
                self._json(404, {"error": "flight plan not found"})
                return
            self._json(200, {"message": "status updated"})
            return

        self._json(404, {"error": "Not found"})


def run(host="0.0.0.0", port=8088):
    init_db()
    server = HTTPServer((host, port), Handler)
    print(f"Low Altitude Control Platform running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()

#!/usr/bin/env python3
"""Online license server. Deploy behind HTTPS; keep ADMIN_TOKEN and LICENSE_PEPPER secret."""
import os, sqlite3, hmac, hashlib, secrets, string, datetime
from flask import Flask, request, jsonify, abort

DB_PATH = os.environ.get("LICENSE_DB", "licenses.sqlite3")
ADMIN_TOKEN = os.environ.get("LICENSE_ADMIN_TOKEN", "")
LICENSE_PEPPER = os.environ.get("LICENSE_PEPPER", "")
if len(ADMIN_TOKEN) < 24 or len(LICENSE_PEPPER) < 32:
    raise SystemExit("Set LICENSE_ADMIN_TOKEN (24+ chars) and LICENSE_PEPPER (32+ chars) in environment.")

app = Flask(__name__)

def db():
    c=sqlite3.connect(DB_PATH)
    c.row_factory=sqlite3.Row
    return c

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS licenses(
            key_hash TEXT PRIMARY KEY, created_at TEXT NOT NULL,
            expires_at TEXT, status TEXT NOT NULL DEFAULT 'active',
            note TEXT DEFAULT '')""")

def digest_key(key):
    return hmac.new(LICENSE_PEPPER.encode(), key.strip().encode(), hashlib.sha256).hexdigest()

def admin_required():
    auth=request.headers.get("Authorization","")
    supplied=auth.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, ADMIN_TOKEN):
        abort(401)

@app.get("/health")
def health():
    return jsonify({"ok":True,"service":"license-server"})

@app.post("/v1/verify")
def verify():
    body=request.get_json(silent=True) or {}
    key=str(body.get("key","")).strip()
    if not key or len(key)>128:
        return jsonify({"valid":False,"message":"Invalid license key"}), 400
    with db() as c:
        row=c.execute("SELECT * FROM licenses WHERE key_hash=?",(digest_key(key),)).fetchone()
    if not row or row["status"]!="active":
        return jsonify({"valid":False,"message":"Key is invalid or revoked"}), 403
    if row["expires_at"]:
        expires=datetime.datetime.fromisoformat(row["expires_at"])
        if datetime.datetime.now(datetime.timezone.utc) >= expires:
            return jsonify({"valid":False,"message":"Key expired"}), 403
    return jsonify({"valid":True,"message":"License verified"})

@app.post("/v1/admin/create")
def create_key():
    admin_required()
    body=request.get_json(silent=True) or {}
    days=int(body.get("days",0))
    if days < 0 or days > 36500:
        return jsonify({"error":"days must be between 0 and 36500 (0 = no expiry)"}),400
    alphabet=string.ascii_uppercase+string.digits
    key="DHRUV-"+ "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(4))
    now=datetime.datetime.now(datetime.timezone.utc)
    expires=(now+datetime.timedelta(days=days)).isoformat() if days else None
    with db() as c:
        c.execute("INSERT INTO licenses(key_hash,created_at,expires_at,status,note) VALUES(?,?,?,?,?)",
                  (digest_key(key),now.isoformat(),expires,"active",str(body.get("note",""))[:200]))
    return jsonify({"key":key,"expires_at":expires,"status":"active"})

@app.post("/v1/admin/revoke")
def revoke_key():
    admin_required()
    key=str((request.get_json(silent=True) or {}).get("key","")).strip()
    with db() as c:
        cur=c.execute("UPDATE licenses SET status='revoked' WHERE key_hash=?",(digest_key(key),))
    return jsonify({"revoked":cur.rowcount==1})

@app.get("/v1/admin/list")
def list_keys():
    admin_required()
    with db() as c:
        rows=c.execute("SELECT created_at,expires_at,status,note FROM licenses ORDER BY created_at DESC").fetchall()
    return jsonify({"licenses":[dict(r) for r in rows]})

init_db()
if __name__=="__main__":
    # For production, use gunicorn/another WSGI server behind HTTPS.
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT","8080")),debug=False)

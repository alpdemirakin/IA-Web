"""
IA Independent Accountants & Advisors — Publications Backend
Flask REST API with admin authentication and publication management.

Run:  python app.py
Default admin: admin / ia_admin_2024  (change via env vars ADMIN_USER / ADMIN_PASS)
"""

import os
import sqlite3
import uuid
import hashlib
import secrets
import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from functools import wraps

from flask import Flask, request, jsonify, send_from_directory, g, redirect
from flask_cors import CORS

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).parent
SITE_DIR = BASE_DIR.parent  # root of the website (IA Web/)
ADMIN_DIR = SITE_DIR / "admin"
# Store DB and uploads in a local path to avoid mounted-volume I/O issues.
# Falls back to next to app.py if DATA_DIR env var not set.
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "ia.db"
UPLOAD_DIR.mkdir(exist_ok=True)

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "ia_admin_2024")

# SMTP config — set via env vars or start.bat
SMTP_HOST     = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT     = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER     = os.environ.get("SMTP_USER", "")      # gönderen Gmail adresi
SMTP_PASS     = os.environ.get("SMTP_PASS", "")      # uygulama şifresi
CONTACT_TO    = os.environ.get("CONTACT_TO", "oznur.ozturk@ia.com.tr")
SECRET_KEY = os.environ.get("SECRET_KEY", secrets.token_hex(32))
ALLOWED_EXT = {".pdf", ".docx", ".xlsx", ".png", ".jpg", ".jpeg"}
MAX_FILE_MB = 20

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# In-memory token store {token: expiry_datetime}
_tokens = {}  # type: ignore
TOKEN_TTL_HOURS = 8

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        # WAL mode not compatible with some mounted filesystems; use DELETE mode
        conn.execute("PRAGMA journal_mode=DELETE")
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS publications (
                id          TEXT PRIMARY KEY,
                category    TEXT NOT NULL CHECK(category IN ('guidance','memorandum','article')),
                title_tr    TEXT NOT NULL,
                title_en    TEXT NOT NULL,
                desc_tr     TEXT NOT NULL DEFAULT '',
                desc_en     TEXT NOT NULL DEFAULT '',
                date_str    TEXT NOT NULL DEFAULT '',
                file_name   TEXT,
                file_path   TEXT,
                created_at  TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        # Seed default password hash if not already set
        existing = conn.execute(
            "SELECT value FROM settings WHERE key='admin_pass_hash'"
        ).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('admin_pass_hash', ?)",
                (_hash(ADMIN_PASS),)
            )
        conn.commit()


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def _hash(password):
    return hashlib.sha256(password.encode()).hexdigest()


def _get_admin_hash():
    """Read password hash from DB (supports runtime password change)."""
    try:
        with sqlite3.connect(str(DB_PATH)) as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key='admin_pass_hash'"
            ).fetchone()
            return row[0] if row else _hash(ADMIN_PASS)
    except Exception:
        return _hash(ADMIN_PASS)


def _issue_token():
    token = secrets.token_hex(32)
    _tokens[token] = datetime.datetime.utcnow() + datetime.timedelta(hours=TOKEN_TTL_HOURS)
    return token


def _valid_token(token):
    expiry = _tokens.get(token)
    if expiry is None:
        return False
    if datetime.datetime.utcnow() > expiry:
        _tokens.pop(token, None)
        return False
    return True


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return jsonify({"error": "Unauthorized"}), 401
        token = auth[7:]
        if not _valid_token(token):
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated


# ---------------------------------------------------------------------------
# Routes — Auth
# ---------------------------------------------------------------------------

@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")
    if username == ADMIN_USER and _hash(password) == _get_admin_hash():
        token = _issue_token()
        return jsonify({"token": token, "expires_in": TOKEN_TTL_HOURS * 3600})
    return jsonify({"error": "Invalid credentials"}), 401


@app.post("/api/auth/change-password")
@require_auth
def change_password():
    data = request.get_json(silent=True) or {}
    current = data.get("current_password", "")
    new_pw  = data.get("new_password", "")

    if _hash(current) != _get_admin_hash():
        return jsonify({"error": "Mevcut şifre hatalı."}), 403
    if len(new_pw) < 6:
        return jsonify({"error": "Yeni şifre en az 6 karakter olmalıdır."}), 422

    new_hash = _hash(new_pw)
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('admin_pass_hash', ?)",
            (new_hash,)
        )
        conn.commit()

    # Invalidate all existing tokens so re-login is required
    _tokens.clear()
    return jsonify({"ok": True})


@app.post("/api/auth/logout")
@require_auth
def logout():
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    _tokens.pop(token, None)
    return jsonify({"ok": True})


@app.get("/api/auth/verify")
@require_auth
def verify():
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Routes — Publications (public read)
# ---------------------------------------------------------------------------

@app.get("/api/publications")
def list_publications():
    db = get_db()
    category = request.args.get("category")
    lang = request.args.get("lang", "both")  # tr | en | both

    query = "SELECT * FROM publications ORDER BY created_at DESC"
    rows = db.execute(query).fetchall()

    result = []
    for row in rows:
        d = dict(row)
        if category and d["category"] != category:
            continue
        pub = {
            "id": d["id"],
            "category": d["category"],
            "date": d["date_str"],
            "has_file": bool(d["file_name"]),
            "file_url": f"/api/publications/{d['id']}/file" if d["file_name"] else None,
            "created_at": d["created_at"],
        }
        if lang in ("both", "tr"):
            pub["title_tr"] = d["title_tr"]
            pub["desc_tr"] = d["desc_tr"]
        if lang in ("both", "en"):
            pub["title_en"] = d["title_en"]
            pub["desc_en"] = d["desc_en"]
        result.append(pub)

    return jsonify(result)


@app.get("/api/publications/<pub_id>")
def get_publication(pub_id):
    db = get_db()
    row = db.execute("SELECT * FROM publications WHERE id=?", (pub_id,)).fetchone()
    if not row:
        return jsonify({"error": "Not found"}), 404
    d = dict(row)
    d.pop("file_path", None)
    d["has_file"] = bool(d.get("file_name"))
    d["file_url"] = f"/api/publications/{pub_id}/file" if d["has_file"] else None
    return jsonify(d)


@app.get("/api/publications/<pub_id>/file")
def download_file(pub_id):
    db = get_db()
    row = db.execute("SELECT file_path, file_name FROM publications WHERE id=?", (pub_id,)).fetchone()
    if not row or not row["file_path"]:
        return jsonify({"error": "No file"}), 404
    return send_from_directory(
        str(UPLOAD_DIR),
        row["file_path"],
        as_attachment=False,
        download_name=row["file_name"],
    )


# ---------------------------------------------------------------------------
# Routes — Publications (admin write)
# ---------------------------------------------------------------------------

@app.post("/api/publications")
@require_auth
def create_publication():
    data = request.get_json(silent=True) or {}
    errors = _validate_pub(data)
    if errors:
        return jsonify({"error": errors}), 422

    pub_id = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()
    db = get_db()
    db.execute(
        """INSERT INTO publications
           (id, category, title_tr, title_en, desc_tr, desc_en, date_str, created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (pub_id, data["category"], data["title_tr"], data["title_en"],
         data.get("desc_tr", ""), data.get("desc_en", ""),
         data.get("date_str", ""), now),
    )
    db.commit()
    return jsonify({"id": pub_id}), 201


@app.put("/api/publications/<pub_id>")
@require_auth
def update_publication(pub_id):
    db = get_db()
    row = db.execute("SELECT id FROM publications WHERE id=?", (pub_id,)).fetchone()
    if not row:
        return jsonify({"error": "Not found"}), 404

    data = request.get_json(silent=True) or {}
    fields = []
    values = []
    for col in ("category", "title_tr", "title_en", "desc_tr", "desc_en", "date_str"):
        if col in data:
            fields.append(f"{col}=?")
            values.append(data[col])
    if not fields:
        return jsonify({"error": "Nothing to update"}), 422
    values.append(pub_id)
    db.execute(f"UPDATE publications SET {', '.join(fields)} WHERE id=?", values)
    db.commit()
    return jsonify({"ok": True})


@app.delete("/api/publications/<pub_id>")
@require_auth
def delete_publication(pub_id):
    db = get_db()
    row = db.execute("SELECT file_path FROM publications WHERE id=?", (pub_id,)).fetchone()
    if not row:
        return jsonify({"error": "Not found"}), 404
    # Remove file if present
    if row["file_path"]:
        fp = UPLOAD_DIR / row["file_path"]
        fp.unlink(missing_ok=True)
    db.execute("DELETE FROM publications WHERE id=?", (pub_id,))
    db.commit()
    return jsonify({"ok": True})


@app.post("/api/publications/<pub_id>/file")
@require_auth
def upload_file(pub_id):
    db = get_db()
    row = db.execute("SELECT file_path FROM publications WHERE id=?", (pub_id,)).fetchone()
    if not row:
        return jsonify({"error": "Not found"}), 404

    f = request.files.get("file")
    if not f:
        return jsonify({"error": "No file provided"}), 422

    ext = Path(f.filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        return jsonify({"error": f"Unsupported file type: {ext}"}), 422

    # Remove old file
    if row["file_path"]:
        (UPLOAD_DIR / row["file_path"]).unlink(missing_ok=True)

    saved_name = f"{pub_id}{ext}"
    f.save(str(UPLOAD_DIR / saved_name))

    db.execute(
        "UPDATE publications SET file_name=?, file_path=? WHERE id=?",
        (f.filename, saved_name, pub_id),
    )
    db.commit()
    return jsonify({"file_url": f"/api/publications/{pub_id}/file"})


# ---------------------------------------------------------------------------
# Static pages — serve admin panel and site through Flask
# ---------------------------------------------------------------------------

@app.route("/")
def root():
    return send_from_directory(str(SITE_DIR), "index.html")

@app.route("/admin/")
@app.route("/admin/index.html")
def admin_login():
    return send_from_directory(str(ADMIN_DIR), "index.html")

@app.route("/admin/dashboard.html")
def admin_dashboard():
    return send_from_directory(str(ADMIN_DIR), "dashboard.html")

@app.route("/pages/<path:filename>")
def site_pages(filename):
    return send_from_directory(str(SITE_DIR / "pages"), filename)

@app.route("/assets/<path:filename>")
def site_assets(filename):
    return send_from_directory(str(SITE_DIR / "assets"), filename)

@app.route("/<path:filename>")
def site_root_files(filename):
    return send_from_directory(str(SITE_DIR), filename)

# ---------------------------------------------------------------------------
# Routes — Contact & RFP forms (send email)
# ---------------------------------------------------------------------------

def _send_email(subject: str, body: str) -> bool:
    """Send an email via SMTP. Returns True on success."""
    if not SMTP_USER or not SMTP_PASS:
        # SMTP not configured — log and return False
        print("[MAIL] SMTP_USER/SMTP_PASS not set, skipping send.")
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = SMTP_USER
        msg["To"] = CONTACT_TO
        msg.attach(MIMEText(body, "html", "utf-8"))
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_USER, CONTACT_TO, msg.as_string())
        return True
    except Exception as exc:
        print(f"[MAIL] Send error: {exc}")
        return False


@app.post("/api/contact")
def contact_form():
    data = request.get_json(silent=True) or {}
    name    = str(data.get("name", "")).strip()
    email   = str(data.get("email", "")).strip()
    phone   = str(data.get("phone", "")).strip()
    subject = str(data.get("subject", "")).strip()
    message = str(data.get("message", "")).strip()

    if not name or not email or not message:
        return jsonify({"error": "Ad, e-posta ve mesaj zorunludur."}), 422

    html_body = f"""
    <h2>IA Web — Yeni İletişim Formu</h2>
    <table cellpadding="6" cellspacing="0" style="border-collapse:collapse;">
      <tr><td><b>Ad Soyad</b></td><td>{name}</td></tr>
      <tr><td><b>E-posta</b></td><td>{email}</td></tr>
      <tr><td><b>Telefon</b></td><td>{phone or '—'}</td></tr>
      <tr><td><b>Konu</b></td><td>{subject or '—'}</td></tr>
    </table>
    <hr/>
    <p><b>Mesaj:</b></p>
    <p style="white-space:pre-wrap;">{message}</p>
    """
    sent = _send_email(f"[IA Web] İletişim: {name}", html_body)
    return jsonify({"ok": True, "sent": sent})


@app.post("/api/rfp")
def rfp_form():
    data = request.get_json(silent=True) or {}
    name    = str(data.get("name", "")).strip()
    company = str(data.get("company", "")).strip()
    email   = str(data.get("email", "")).strip()
    phone   = str(data.get("phone", "")).strip()
    service = str(data.get("service", "")).strip()
    message = str(data.get("message", "")).strip()

    if not name or not email or not service:
        return jsonify({"error": "Ad, e-posta ve hizmet zorunludur."}), 422

    SERVICE_LABELS = {
        "accounting": "Muhasebe",
        "payroll": "Bordro",
        "tax": "Vergi",
        "paralegal": "Hukuk Desteği",
        "all": "Tüm Hizmetler",
    }
    service_label = SERVICE_LABELS.get(service, service)

    html_body = f"""
    <h2>IA Web — Yeni Teklif Talebi (RFP)</h2>
    <table cellpadding="6" cellspacing="0" style="border-collapse:collapse;">
      <tr><td><b>Ad Soyad</b></td><td>{name}</td></tr>
      <tr><td><b>Şirket</b></td><td>{company or '—'}</td></tr>
      <tr><td><b>E-posta</b></td><td>{email}</td></tr>
      <tr><td><b>Telefon</b></td><td>{phone or '—'}</td></tr>
      <tr><td><b>Hizmet</b></td><td>{service_label}</td></tr>
    </table>
    <hr/>
    <p><b>Ek Bilgi:</b></p>
    <p style="white-space:pre-wrap;">{message or '—'}</p>
    """
    sent = _send_email(f"[IA Web] Teklif Talebi: {name} / {company}", html_body)
    return jsonify({"ok": True, "sent": sent})


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _validate_pub(data):
    if data.get("category") not in ("guidance", "memorandum", "article"):
        return "category must be guidance, memorandum, or article"
    if not data.get("title_tr", "").strip():
        return "title_tr is required"
    if not data.get("title_en", "").strip():
        return "title_en is required"
    return None


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    print(f"IA Backend starting on http://localhost:{port}")
    print(f"Admin user: {ADMIN_USER}")
    app.run(host="0.0.0.0", port=port, debug=debug)

import os
import sqlite3
import string
import random
from urllib.parse import urlparse
from flask import Flask, request, redirect, jsonify, render_template, g

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "urls.db")
SHORT_CODE_LENGTH = 6

app = Flask(__name__)
app.config["DATABASE"] = DB_PATH


def get_db():
    db = getattr(g, "db", None)
    if db is None:
        db = g.db = sqlite3.connect(app.config["DATABASE"])
        db.row_factory = sqlite3.Row
    return db


def init_db():
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            original_url TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    db.commit()


@app.teardown_appcontext
def close_db(exception=None):
    db = getattr(g, "db", None)
    if db is not None:
        db.close()


def is_valid_url(url):
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and parsed.netloc != ""
    except Exception:
        return False


def generate_code(length=SHORT_CODE_LENGTH):
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(length))


def create_unique_code():
    db = get_db()
    while True:
        code = generate_code()
        exists = db.execute("SELECT 1 FROM urls WHERE code = ?", (code,)).fetchone()
        if not exists:
            return code


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/api/shorten", methods=["POST"])
def shorten_url():
    data = request.get_json() or {}
    original_url = data.get("url") or request.form.get("url")
    if not original_url:
        return jsonify({"error": "Missing url parameter."}), 400

    if not is_valid_url(original_url):
        return jsonify({"error": "Please provide a valid http:// or https:// URL."}), 400

    db = get_db()
    row = db.execute("SELECT code FROM urls WHERE original_url = ?", (original_url,)).fetchone()
    if row:
        code = row["code"]
    else:
        code = create_unique_code()
        db.execute("INSERT INTO urls (code, original_url) VALUES (?, ?)", (code, original_url))
        db.commit()

    short_url = request.host_url.rstrip("/") + "/" + code
    return jsonify({"short_url": short_url, "code": code, "original_url": original_url})


@app.route("/<string:code>")
def redirect_short_url(code):
    db = get_db()
    row = db.execute("SELECT original_url FROM urls WHERE code = ?", (code,)).fetchone()
    if row:
        return redirect(row["original_url"])
    return jsonify({"error": "Short URL not found."}), 404


if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
